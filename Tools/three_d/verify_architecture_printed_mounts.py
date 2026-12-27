"""Replay mapped wall and overhead panels against the source artwork and the saved mount offsets."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np
import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_map_tables import cell


def read_mount_cells(path,ledger,inv):
    """Read the original entities and their backing cells without loading unrelated map objects."""
    selected = {e['uid'] for e in ledger} | {n[1] for e in ledger for n in e['neighbors']}
    groups = re.split(rb'(?m)^- proto:[ \t]*',path.read_bytes())
    body = [groups[0]]
    for group in groups[1:]:
        prefix,*rows = re.split(rb'(?m)^  - uid: ',group)
        keep = [row for row in rows if int(row.partition(b'\n')[0]) in selected or
                re.search(rb'(?m)^    - type: (MapGrid|Map)\s*$',row)]
        if keep:
            body.extend([b'- proto: ',prefix])
            for row in keep:
                body.extend([b'  - uid: ',row])
    with TemporaryDirectory() as temp:
        source = Path(temp)/'mount.yml'
        source.write_bytes(b''.join(body))
        return scene.read_map(source,inv.get('mapPrototypeMigrations'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument('--roadsigns',action='store_true')
    variant.add_argument('--banner',action='store_true')
    parser.add_argument('--neighbors',type=Path,help='Ledger from architecture_mount_neighbors.py')
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    family = 'tse_banner' if args.banner else 'road_signs' if args.roadsigns else 'printed_mounts'
    added = bm.load_models(bm.WORLD_SOURCE/('colony_architecture_'+family+'.yml'))
    stock = [m for m in bm.load_models(bm.WORLD_SOURCE/'garrison_printed_props.yml') if
             m['referencePrototype'].startswith(('AU14WallFlag','RMCOverheadBillboard'))]
    stock += bm.load_models(bm.WORLD_SOURCE/'garrison_decor_final_cloud.yml',scene_model_ids={'CMU3DAU14WallFlagUPPDecorFinalCloud'})
    panels = {ref:m for m in added+stock for ref in m['sourcePrototypes']}
    if args.roadsigns or args.banner:
        panels = {m['referencePrototype']:m for m in added}
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    files = list(bm.model_files(bm.WORLD_SOURCE))
    binding = {p:r['id'] for _,rows in files for r in rows for p in r.get('sourcePrototypes',[])}
    art = Sources()
    counts = Counter()
    ledger = json.loads(args.neighbors.read_bytes()) if args.neighbors else []
    seen = set()
    for row in inv['maps']:
        if row['path'] in seen or not panels.keys() & row['prototypeCounts'].keys():
            continue
        seen.add(row['path'])
        path = bm.ROOT/row['path']
        entries = [e for e in ledger if e['path'] == row['path'] and e['prototype'] in panels]
        expected = {ref: n for ref, n in row['prototypeCounts'].items() if ref in panels}
        if Counter(e['prototype'] for e in entries) == expected:
            h, recs = read_mount_cells(path, entries, inv)
        else:
            h, recs = scene.read_map(path, inv.get('mapPrototypeMigrations'))
        targets = {uid for uid,r in recs.items() if r['prototype'] in panels}
        cells = {(p,x+dx,y+dy) for p,x,y in (cell(recs[k]) for k in targets)
                 for dx in (-1,0,1) for dy in (-1,0,1)}
        local = {uid for uid,r in recs.items() if cell(r) in cells}
        for uid in list(local):
            parent = recs[uid]['components'].get('Transform',{}).get('parent')
            while parent in recs and parent not in local:
                local.add(parent)
                parent = recs[parent]['components'].get('Transform',{}).get('parent')
        records = {uid:recs[uid] for uid in local}
        for r in records.values():
            if 'MapGrid' in r['components']:
                r['components']['MapGrid']['chunks'] = {}
        refs = {r['prototype'] for r in records.values() if r['prototype']}
        lib = bm.load_models(parsed_files=files,scene_model_ids={binding[p] for p in refs if p in binding})
        defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs}
        world = scene.build_scene(h,records,{**inv,'prototypes':[p for p in inv['prototypes'] if p['id'] in refs]},lib,defaults)
        world['map']['path'] = row['path']
        world['instances'] = [e for e in world['instances'] if e['id'] in targets]
        entities = {e['id']:e for e in world['instances']}
        assert entities.keys()==targets and all(e['matchKind']=='exact' for e in entities.values())
        for whole in (False,True):
            raw,_ = export_region(world,lib,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            file = args.output/(path.parent.name+'-'+path.stem+('-whole' if whole else '-region')+'.glb')
            file.write_bytes(raw)
            roots,trace = placed_meshes(file)
            assert roots.keys()==targets
            for uid,e in entities.items():
                ref = e['prototype']
                model = panels[ref]
                root = roots[uid]
                ox,oy,oz = e.get('renderOffset',(0,0,0))
                x,y,z = e['position']
                assert math.dist(root['translation'],[x+ox,z+oz,-y-oy])<1e-5
                if placed:=records[uid]['components'].get('Sprite',{}).get('offset'):
                    assert np.allclose(e['materialOffset'],scene.finite_vector(placed))
                if not whole:
                    counts[ref]+=1
                if model in stock:
                    continue
                # Normalize mount yaw to sample the panel in its own local XZ frame.
                root.pop('rotation',None)
                image = art.frame(model['referenceRsi'],model['referenceState'])
                offset,_ = scene.finite_vector(defaults[ref]['Sprite'].get('offset','0,0'))
                top = (2.24 if ref.startswith(('AU14','RMCBanner')) else 2.72 if 'Wallmount' in ref else 2.84) + image.getbbox()[1]/32
                points = np.array([(offset+(x+.5-image.width/2)/32,top-(y+.5)/32)
                                   for y in range(image.height) for x in range(image.width)])
                _,pixels = trace(root,points,front=True)
                expected = np.array(image).reshape(-1,4)
                visible = expected[:,3]>0
                assert np.array_equal(pixels[:,3],expected[:,3]) and np.array_equal(pixels[visible],expected[visible]), (path,uid,ref)
        print(path.name,len(targets),'panels',flush=True)
    assert sum(counts.values())==(5 if args.banner else 23 if args.roadsigns else 261), counts
    # The canonical UA flag also acquired exact aliases in its GLB extras.
    snapshot = added if args.roadsigns or args.banner else added+[panels['AU14WallFlagUA']]
    raws = {m['id']+'.glb':bm.glb_bytes(m) for m in snapshot}
    hashes = json.dumps({k:sha256(v).hexdigest() for k,v in raws.items()},indent=2,sort_keys=True)
    folder = args.output.parent/(family+'-'+sha256(hashes.encode()).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    for name,raw in [*raws.items(),('snapshot.json',hashes.encode())]:
        if (folder/name).exists():
            assert (folder/name).read_bytes()==raw
        else:
            (folder/name).write_bytes(raw)
    print(folder,sum(counts.values()),'placements')


if __name__=='__main__':
    main()
