"""Replay all saved Mohawk radio faces and the adjacent bulkhead in both export modes."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np
import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_printed_mounts import read_mount_cells


def check_face(model, root, trace, art):
    image = art.frame(model['referenceRsi'],model['referenceState'])
    xy = np.array([((x-15.5)/32,1.55+(15.5-y)/32) for y in range(32) for x in range(32)])
    root = dict(root,rotation=[0,0,0,1])
    _,paint = trace(root,xy,front=True,highest=True)
    expected = np.asarray(image).reshape(-1,4)
    visible = expected[:,3]>0
    assert np.array_equal(expected[:,3],paint[:,3]) and np.array_equal(expected[visible],paint[visible]),model['id']
    return int(visible.sum())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neighbors',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_mohawk_intercoms.yml')
    by_proto = {p:m for m in models for p in m['sourcePrototypes']}
    ledger = json.loads(args.neighbors.read_bytes())
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    files = [item for family in ('mohawk_intercoms','ship_hulls')
             for item in bm.model_files(bm.WORLD_SOURCE/('colony_architecture_'+family+'.yml'))]
    defs = {d['id']:d for _,rows in files for d in rows if d['type']=='cmu3DModel'}
    bindings = {p:i for i,d in defs.items() for p in d.get('sourcePrototypes',[])}
    art = Sources()
    counts, rows = Counter(), []
    for name in sorted({r['path'] for r in ledger}):
        group = [r for r in ledger if r['path']==name]
        wanted = {r['uid']:r for r in group}
        header,records = read_mount_cells(bm.ROOT/name,group,inv)
        refs = {r['prototype'] for r in records.values() if r['prototype']}
        defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs}
        for uid,r in records.items():
            if grid:=r['components'].get('MapGrid'):
                pts = [e['pos'] for e in group if e['grid']==uid]
                grid['chunks'] = {k:c for k,c in grid['chunks'].items() if any(
                    tuple(math.floor(v/c.get('size',16)) for v in pt)==scene.finite_vector(c['ind']) for pt in pts)}
        hosts = {}
        for uid,row in wanted.items():
            east = by_proto[row['prototype']]['sourceSpriteOffset'][0]==.625
            shift = [1,0] if east else [0,1]
            hosts[uid] = [n[1] for n in row['neighbors'] if n[2:]==shift and
                          bindings.get(n[0],'').startswith('CMU3DShipHull')]
            assert hosts[uid],(name,uid)
        active = set(wanted).union(*hosts.values())
        ids = {bindings[records[u]['prototype']] for u in active}
        library = bm.load_models(parsed_files=files,scene_model_ids=ids)
        sc = scene.build_scene(header,records,{**inv,'prototypes':[p for p in inv['prototypes'] if p['id'] in refs]},library,defaults)
        sc['map']['path'] = name
        sc['tiles'] = []
        sc['instances'] = [e for e in sc['instances'] if e['id'] in active]
        for whole in (False,True):
            raw,_ = export_region(sc,library,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            f = args.output/(Path(name).stem+('-whole.glb' if whole else '-region.glb'))
            f.write_bytes(raw)
            roots,trace = placed_meshes(f)
            assert active <= roots.keys(),(name,active-roots.keys())
            for uid,row in wanted.items():
                model = by_proto[row['prototype']]
                east = model['sourceSpriteOffset'][0]==.625
                root = roots[uid]
                x,y = row['pos']
                assert math.dist((root['translation'][0],root['translation'][2]),(x,-y))<1e-5,(name,uid)
                q = root.get('rotation',[0,0,0,1])
                assert abs(2*math.atan2(q[1],q[3])-(-math.pi/2 if east else 0))<1e-5,(name,uid,q)
                pixels = check_face(model,root,trace,art)
                art_frame = np.asarray(art.frame(model['referenceRsi'],'intercom'))
                py,px = np.where(art_frame[:,:,3]>0)
                u = (px-15.5)/32
                heights = 1.55+(15.5-py)/32
                distances = []
                for h in hosts[uid]:
                    host = roots[h]
                    delta = np.array(host['translation'])-root['translation']
                    sample = np.column_stack((-u+delta[2] if east else u-delta[0],heights-delta[1]))
                    depths,_ = trace(host,sample,side=east,front=not east,lowest=east,highest=not east)
                    distance = depths+delta[0] if east else -(depths+delta[2])
                    distances.append(abs(distance-.5))
                assert np.max(np.min(distances,axis=0))<1e-5,(name,uid,hosts[uid])
                if not whole:
                    counts[row['prototype']]+=1
                    rows.append(dict(map=name,uid=uid,hosts=hosts[uid],pixels=pixels))
    assert sum(counts.values())==44 and len(counts)==8
    raw_assets = {m['id']+'.glb':bm.glb_bytes(m) for m in models}
    manifest = json.dumps({k:sha256(v).hexdigest() for k,v in raw_assets.items()},sort_keys=True,indent=2).encode()
    snapshot = args.output.parent/('mohawk-intercoms-'+sha256(manifest).hexdigest()[:12])
    snapshot.mkdir(exist_ok=True)
    for file,payload in {**raw_assets,'snapshot.json':manifest}.items():
        dest = snapshot/file
        if dest.exists():
            assert dest.read_bytes()==payload
        else:
            dest.write_bytes(payload)
    (args.output/'placements.json').write_text(json.dumps(rows,indent=2))
    print(snapshot,counts)


if __name__=='__main__':
    main()
