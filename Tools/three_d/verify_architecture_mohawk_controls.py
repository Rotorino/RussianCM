"""Verify each fixed control against the saved hull face and directional RSI."""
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
from author_architecture_mohawk_controls import HEIGHT
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_printed_mounts import read_mount_cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neighbors', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    ledger = json.loads(args.neighbors.read_bytes())
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    files = [f for family in ('mohawk_controls','ship_hulls') for f in
             bm.model_files(bm.WORLD_SOURCE/('colony_architecture_'+family+'.yml'))]
    switches = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_mohawk_controls.yml')
    by_owner = {p:m for m in switches for p in m['sourcePrototypes']}
    parents = {p:m['id'] for _,rows in files for m in rows for p in m.get('sourcePrototypes',[])}
    art = Sources()
    counts = Counter()
    proofs = []
    for path in sorted({r['path'] for r in ledger}):
        group = [r for r in ledger if r['path']==path and r['prototype'] in by_owner]
        if not group:
            continue
        header, records = read_mount_cells(bm.ROOT/path, group, catalog)
        defaults = {r['prototype']:inventory.component_map(resolver.resolve(r['prototype']))
                    for r in records.values() if r['prototype']}
        hosts = {}
        for row in group:
            sprite = defaults[row['prototype']]['Sprite']
            dx,dy = scene.finite_vector(sprite['offset'])
            yaw = scene.radians(row['yaw'])
            normal = (round(dx*math.cos(yaw)-dy*math.sin(yaw)),round(dx*math.sin(yaw)+dy*math.cos(yaw)))
            if (dx,dy)==(.15625,-.5):
                normal=(1,0)
            hosts[row['uid']] = [n[1] for n in row['neighbors'] if tuple(n[2:])==normal and
                                 parents.get(n[0],'').startswith('CMU3DShipHull')]
            assert hosts[row['uid']], (path,row)
        active = set(hosts).union(*hosts.values())
        ids = {parents[records[u]['prototype']] for u in active}
        ids.update(m['id'] for m in switches)
        models = bm.load_models(parsed_files=files, scene_model_ids=ids)
        by_id = {m['id']:m for m in models}
        data = scene.build_scene(header,records,catalog,models,defaults)
        data['instances'] = [e for e in data['instances'] if e['id'] in active]
        data['map']['path'] = path
        data['tiles'] = []
        for whole in (False,True):
            raw,_ = export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=whole)
            output = args.out/(Path(path).stem+('-whole' if whole else '-region')+'.glb')
            output.write_bytes(raw)
            roots,trace = placed_meshes(output)
            for row in group:
                uid = row['uid']
                node = roots[uid]
                model = by_id[node['extras']['modelId']]
                yaw = scene.radians(row['yaw'])
                direction = (0,2,1,3)[round(yaw/(math.pi/2))%4] if model['sourceDirections']==4 else 0
                assert model.get('referenceDirection',0)==direction and node['extras']['matchKind']=='exact'
                image = np.asarray(art.frame(model['referenceRsi'],model['referenceState'],direction))
                x,y = row['pos']
                east = tuple(model['sourceSpriteOffset'])==(.15625,-.5)
                expected = (x,0,-y-(.15625 if east else 0))
                assert np.allclose(node['translation'],expected,atol=1e-5)
                q = node.get('rotation',[0,0,0,1])
                angle = 2*math.atan2(q[1],q[3])
                assert abs(math.remainder(angle-(-math.pi/2 if east else 0),2*math.pi))<1e-5
                points = np.array([((px-15.5)/32,HEIGHT+(15.5-py)/32) for py in range(32) for px in range(32)])
                _,paint = trace(dict(node,rotation=[0,0,0,1]),points,front=True,highest=True)
                source = image.reshape(-1,4)
                mask = source[:,3]>0
                assert np.array_equal(mask,paint[:,3]>0) and np.array_equal(source[mask],paint[mask])
                u,h = points[mask].T
                gaps = []
                for host_uid in hosts[uid]:
                    host = roots[host_uid]
                    delta = np.array(host['translation'])-node['translation']
                    pts = np.column_stack((-u+delta[2] if east else u-delta[0],h-delta[1]))
                    z,_ = trace(host,pts,side=east,front=not east,lowest=east,highest=not east)
                    gaps.append(abs((z+delta[0] if east else -(z+delta[2]))-.5))
                assert np.min(gaps,axis=0).max()<1e-5,(path,uid,np.unique(gaps))
                if not whole:
                    counts[row['prototype']]+=1
                    proofs.append(dict(path=path,uid=uid,prototype=row['prototype'],hosts=hosts[uid],pixels=int(mask.sum())))
    assert sum(counts.values())==32 and len(counts)==16
    assets = {m['id']+'.glb':bm.glb_bytes(m) for m in switches}
    manifest = json.dumps({k:sha256(v).hexdigest() for k,v in assets.items()},sort_keys=True,indent=2).encode()
    snapshot = args.out.parent/('mohawk-controls-'+sha256(manifest).hexdigest()[:12])
    snapshot.mkdir(exist_ok=True)
    for name,payload in {**assets,'snapshot.json':manifest,'placements.json':json.dumps(proofs,indent=2).encode()}.items():
        dest = snapshot/name
        if dest.exists():
            assert dest.read_bytes()==payload
        else:
            dest.write_bytes(payload)
    print(snapshot,len(assets),'models',len(proofs),'placements',sum(r['pixels'] for r in proofs),'mounted pixels')


if __name__=='__main__':
    main()
