"""Replay each occupied/unoccupied seat skin and every saved aircraft seat transform."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
import math
import struct
from pathlib import Path
from itertools import combinations
from tempfile import TemporaryDirectory

import numpy as np
import build_models as bm
import inventory
import scene
import surfaces
from author_architecture_mohawk_seats import RSI
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from placement import vector


def check_face(root, trace, image):
    foot = image.getbbox()[3]
    points = np.array([((x-15.5)/32,(foot-y-.5)/32)
                       for y in range(32) for x in range(32)])
    _,rgba = trace(root,points,front=True,highest=True)
    source = np.asarray(image).reshape(-1,4)
    visible = source[:,3]>0
    assert np.array_equal(source[:,3],rgba[:,3]) and np.array_equal(source[visible],rgba[visible])


def check_seat_clearance(placements, poses):
    """Test all reachable restraint combinations at the saved centers."""
    checked = set()
    for (a,ma,ca),(b,mb,cb) in combinations(placements,2):
        delta = cb-ca
        if np.max(np.abs(delta)) > 1:
            continue
        key = (ma,mb,*np.round(delta,6))
        if key in checked:
            continue
        checked.add(key)
        for left in poses[ma]:
            for right in poses[mb]:
                extent = np.minimum(left[:,None,1],right[:,1]+delta)-np.maximum(left[:,None,0],right[:,0]+delta)
                assert not np.any(np.all(extent>1e-5,axis=-1)),(a,b,key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neighbors',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--full-candidate',type=Path, help='Replay all 50 owners from the private candidate definitions')
    parser.add_argument('--cabin',action='store_true',help='Replay both integrated seat batches at their physical mounts')
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    path = args.full_candidate or bm.WORLD_SOURCE/'colony_architecture_mohawk_seats.yml'
    if args.full_candidate:
        surfaces.SOURCE = path.parent
        surfaces.load_surfaces.cache_clear()
    files = list(bm.model_files(path))
    if args.cabin:
        files.extend(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_cabin_seats.yml'))
    models = bm.load_models(parsed_files=files)
    by_id = {m['id']:m for m in models}
    source_models = [d for _,rows in files for d in rows if d['type']=='cmu3DModel']
    refs = {p for m in models for p in m['sourcePrototypes']}
    art = Sources()
    assets = {}
    with TemporaryDirectory() as temp:
        for model in models:
            filename = model['id']+'.glb'
            assets[filename] = bm.glb_bytes(model)
            f = Path(temp)/filename
            f.write_bytes(assets[filename])
            size, = struct.unpack_from('<I',assets[filename],12)
            doc = json.loads(assets[filename][20:20+size])
            _,trace = placed_meshes(f,standalone=True)
            for state in model['spriteStates']:
                scene_index = doc['extras']['spriteStaticScenes'][state]
                root = {'children':doc['scenes'][scene_index]['nodes']}
                check_face(root,trace,art.frame(RSI,state,model['referenceDirection']))
    ledger = [r for r in json.loads(args.neighbors.read_bytes()) if r['prototype'] in refs]
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs}
    poses = {m['id']:[np.array([[vector(p['min']),vector(p['max'])] for p in state['frames'][0]['parts']])
                       for state in m['spriteStates'].values()] for m in models}
    rows = []
    anchor_counts = Counter()
    for name in sorted({r['path'] for r in ledger}):
        group = {r['uid']:r for r in ledger if r['path']==name}
        header,records = scene.read_map(bm.ROOT/name,inv['mapPrototypeMigrations'])
        sc = scene.build_scene(header,records,inv,source_models,defaults)
        sc['map']['path'] = name
        sc['tiles'] = []
        sc['instances'] = [e for e in sc['instances'] if e['id'] in group]
        actual = {e['id'] for e in sc['instances'] if e.get('modelId') in by_id}
        assert actual==group.keys(),(name,[(e['id'],e.get('unsupportedState'),e.get('modelId')) for e in sc['instances'] if e['id'] not in actual],group.keys()-actual)
        for whole in (False,True):
            data,_ = export_region(sc,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            f = args.out/(Path(name).stem+('-whole' if whole else '-region')+'.glb')
            f.write_bytes(data)
            roots,trace = placed_meshes(f)
            assert roots.keys()==group.keys()
            centers = set()
            placements = []
            mounts = defaultdict(list)
            for e in sc['instances']:
                uid,proto = e['id'],e['prototype']
                comp = defaults[proto]
                saved = records[uid]['components']
                assert set(saved)=={'Transform'},(name,uid,saved.keys())
                xf = {**comp['Transform'],**saved['Transform']}
                yaw = scene.radians(xf.get('rot',0))
                direction = (0,2,1,3)[round(yaw/(math.pi/2))%4]
                model = by_id[e['modelId']]
                dx,dy = scene.finite_vector(comp['Sprite']['offset'])
                assert np.allclose((dx,dy),model['sourceSpriteOffset'])
                assert np.allclose((dx,dy),vector(model['groundOffset']))
                x,y = group[uid]['pos']
                expected = [x+dx*math.cos(yaw)-dy*math.sin(yaw), e.get('elevation',0),
                            -(y+dx*math.sin(yaw)+dy*math.cos(yaw))]
                root = roots[uid]
                assert math.dist(root['translation'],expected)<1e-5,(name,uid,root['translation'],expected)
                center = tuple(round(v,5) for v in expected)
                assert center not in centers,(name,uid,center)
                centers.add(center)
                mounts[group[uid]['grid'],x,y].append(expected)
                state = comp['Sprite']['layers'][0]['state']
                assert model['referenceDirection']==direction and model['referenceState']==state,(uid,direction,model['id'])
                assert abs(root.get('rotation',[0,0,0,1])[1])<1e-5,(uid,root.get('rotation'))
                check_face(root,trace,art.frame(RSI,state,direction))
                placements.append((uid,model['id'],np.array([expected[0],-expected[2],expected[1]])))
                if not whole:
                    rows.append(dict(map=name,uid=uid,prototype=proto,direction=direction,state=state,position=expected))
            check_seat_clearance(placements,poses)
            if args.cabin:
                for occupants in mounts.values():
                    assert len(occupants)<=2
                    if len(occupants)==2:
                        assert abs(math.dist(*occupants)-.5)<1e-5,(name,occupants)
                if not whole:
                    anchor_counts.update(len(occupants) for occupants in mounts.values())
        print(Path(name).name,len(group),'seat owners',flush=True)
    expected = (364,50) if args.full_candidate or args.cabin else (68,16)
    assert (len(rows),len({r['prototype'] for r in rows}))==expected
    if args.cabin:
        assert anchor_counts=={1:44,2:160},anchor_counts
    (args.out/'placements.json').write_text(json.dumps(rows,indent=2))
    if args.cabin:
        assets = {k:v for k,v in assets.items() if k.startswith('CMU3DMohawkCabinSeat')}
    manifest = json.dumps({k:sha256(v).hexdigest() for k,v in assets.items()},sort_keys=True,indent=2).encode()
    snapshot = args.out.parent/(('mohawk-cabin-seats-' if args.cabin else 'mohawk-seats-')+sha256(manifest).hexdigest()[:12])
    snapshot.mkdir(exist_ok=True)
    for name,raw in {**assets,'snapshot.json':manifest}.items():
        dest = snapshot/name
        if dest.exists():
            assert dest.read_bytes()==raw
        else:
            dest.write_bytes(raw)
    print(snapshot,Counter((r['state'],r['direction']) for r in rows))


if __name__=='__main__':
    main()
