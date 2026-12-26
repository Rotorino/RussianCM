"""Replay the saved ladder layer, local slab cuts and aligned Hunter deck pairs."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory

import build_models as bm
import inventory
import scene
from export_scene import export_region
from multiz import stack_scenes


def read_neighborhood(path, refs, catalog, temp):
    groups = re.split(rb'(?m)^- proto:[ \t]*',path.read_bytes())
    body = [groups[0]]
    encoded = {r.encode() for r in refs}
    for group in groups[1:]:
        name = group.partition(b'\n')[0].strip().strip(b'"\'')
        if name in encoded or re.search(rb'(?m)^    - type: (MapGrid|Map)\s*$',group):
            body.extend([b'- proto: ',group])
    temp.write_bytes(b''.join(body))
    header,records = scene.read_map(temp,catalog.get('mapPrototypeMigrations'))
    cells = defaultdict(list)
    for r in records.values():
        if r['prototype'] in refs:
            xf = r['components']['Transform']
            cells[xf['parent']].append(scene.finite_vector(xf['pos']))
    for uid,r in records.items():
        grid = r['components'].get('MapGrid')
        if grid:
            grid['chunks'] = {k:c for k,c in grid.get('chunks',{}).items() if
                any(tuple(math.floor(v/c.get('size',16)) for v in pt)==scene.finite_vector(c['ind']) for pt in cells[uid])}
    return header,records


def gltf(world,models,whole):
    raw,_ = export_region(world,models,[0,0,0],100000,False,True,all_levels=True,whole_scene=whole)
    size = struct.unpack_from('<I',raw,12)[0]
    return json.loads(raw[20:20+size])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--all', action='store_true', help='Replay the complete saved traversal inventory.')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_traversal_ladders.yml')
    if args.all:
        for file in ('garrison_ladders.yml','colony_architecture_short_ladders.yml'):
            models.extend(bm.load_models(bm.WORLD_SOURCE/file))
    refs = {ref for m in models for ref in m['sourcePrototypes']}
    data = inventory.load_prototypes(bm.ROOT,include_art=False)[0]
    resolver = inventory.Resolver(data['entity'])
    defaults = {r:inventory.component_map(resolver.resolve(r)) for r in refs}
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    catalog['prototypes'] = [r for r in catalog['prototypes'] if r['id'] in refs]
    library = {m['id']:m for m in models}
    failures = []
    counted = Counter()
    apertures = Counter()
    hunter = []
    by_path = {}
    with TemporaryDirectory() as temp:
        for row in catalog['maps']:
            if not refs.intersection(row['prototypeCounts']):
                continue
            path = bm.ROOT/row['path']
            h,recs = read_neighborhood(path,refs,catalog,Path(temp)/'map.yml')
            world = scene.build_scene(h,recs,catalog,models,defaults)
            world['map']['path'] = row['path']
            world['instances'] = [e for e in world['instances'] if e['prototype'] in refs]
            world['tiles'] = [t for t in world['tiles'] if t.get('openingSources')]
            marked = defaultdict(dict)
            for cut in world['diagnostics']['slabOpenings']['applied']:
                marked[cut['id']][cut['kind']] = cut['bounds']
                apertures[cut['kind']] += 1
            entities = {}
            travel = {}
            for e in world['instances']:
                uid = e['id']
                counted[e['prototype']] += 1
                if not e.get('modelId'):
                    failures.append([path.name,uid,e['prototype'],e.get('unsupportedState')])
                    continue
                model = library[e['modelId']]
                assert e['matchKind']=='exact' and e['spriteState']==model['referenceState']
                empty = uid in world['diagnostics']['slabOpenings'].get('alreadyOpenLadders',[])
                if empty:
                    apertures['alreadyOpen'] += 1
                assert marked[uid].keys()==(set() if empty else {k for k in ('floorOpening','ceilingOpening') if k in model})
                owner = {**defaults[e['prototype']].get('CMUZLevelLadder',{}),
                         **recs[uid]['components'].get('CMUZLevelLadder',{})}
                if owner:
                    key = tuple(round(v,3) for v in e['position'][:2])
                    travel.setdefault(key,[]).append((uid,owner,marked[uid],empty,model['referenceState']))
                entities[uid] = e
            by_path['/'+row['path'].split('/Resources/',1)[1]] = travel
            for whole in (False,True):
                doc = gltf(world,models,whole)
                nodes = {n['extras']['savedUid']:n for n in doc.get('nodes',[]) if 'savedUid' in n.get('extras',{})}
                assert nodes.keys()==entities.keys()
                cuts = {s['id']:n['extras']['floorFragments'] for n in doc['nodes'] for s in n.get('extras',{}).get('openingSources',[]) if s['kind']=='floorOpening'}
                assert cuts.keys()=={uid for uid,by in marked.items() if 'floorOpening' in by}
                for uid,fragments in cuts.items():
                    l,b,r,t = marked[uid]['floorOpening']
                    assert math.isclose(sum((x1-x0)*(y1-y0) for x0,y0,x1,y1 in fragments),1-(r-l)*(t-b),abs_tol=1e-5)
                for uid,e in entities.items():
                    xf = recs[uid]['components'].get('Sprite',{})
                    model = library[e['modelId']]
                    dx,dy = scene.finite_vector(xf.get('offset',model.get('groundOffset',[0,0])))
                    x,y,z = e['position']
                    yaw = e['yaw']
                    assert math.dist(nodes[uid]['translation'],[x+dx*math.cos(yaw)-dy*math.sin(yaw),z+e.get('elevation',0),-y-dx*math.sin(yaw)-dy*math.cos(yaw)])<1e-5
            if path.stem in ('huntership','huntership_upper','huntership_lower'):
                world['map']['level'] = {'huntership':0,'huntership_lower':-1,'huntership_upper':1}[path.stem]
                hunter.append(world)
            print(path.name,len(entities),len(failures),'cumulative fallbacks',flush=True)
    stack = stack_scenes(hunter)
    pairs = 0
    for lower in stack['tiles']:
        if not lower.get('ceilingFragments'):
            continue
        upper = next(t for t in stack['tiles'] if t['level']==lower['level']+1 and t['x']==lower['x'] and t['y']==lower['y'])
        assert upper['floorFragments']==lower['ceilingFragments']
        pairs+=1
    for whole in (False,True):
        nodes=gltf(stack,models,whole)['nodes']
        assert sum(any(c['kind']=='floorOpening' for c in n.get('extras',{}).get('openingSources',[])) for n in nodes)==pairs
    aligned = []
    for name,m in data['gameMap'].items():
        levels = [*reversed(m.get('mapsBelow',[])),m['mapPath'],*m.get('mapsAbove',[])]
        for low,high in zip(levels,levels[1:]):
            lower,upper = by_path.get(low,{}),by_path.get(high,{})
            for key in lower.keys() & upper.keys():
                for a,up,lower_cuts,empty_low,_ in lower[key]:
                    for b,down,upper_cuts,empty_high,cover in upper[key]:
                        if not up.get('canMoveUp') or not down.get('canMoveDown'):
                            continue
                        if cover!='maintenancehatch_alt' and not empty_low and not empty_high:
                            l,bottom,r,t = lower_cuts['ceilingOpening']
                            x,y,u,v = upper_cuts['floorOpening']
                            assert min(r,u)>max(l,x) and min(t,v)>max(bottom,y), (name,key,a,b)
                        aligned.append([name,low,high,key,a,b,cover=='maintenancehatch_alt',empty_low,empty_high])
    print('Hunter aligned pairs',pairs,'all configured pairs',len(aligned),'placements',sum(counted.values()),apertures,'fallbacks',failures,flush=True)
    (args.output/'traversal-ladder-replay.json').write_text(json.dumps(dict(counts=counted,apertures=apertures,alignedHunterPairs=pairs,aligned=aligned,failures=failures),indent=2))
    assert pairs==12 and not failures and sum(counted.values())==(497 if args.all else 97)
    raws={m['id']+'.glb':bm.glb_bytes(m) for m in models}
    hashes=json.dumps({n:sha256(v).hexdigest() for n,v in raws.items()},sort_keys=True,indent=2)
    folder=args.output/('traversal_ladders-'+sha256(hashes.encode()).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    for name,raw in [*raws.items(),('snapshot.json',hashes.encode())]:
        if (folder/name).exists():
            assert (folder/name).read_bytes()==raw
        else:
            (folder/name).write_bytes(raw)
    print(folder)


if __name__=='__main__':
    main()
