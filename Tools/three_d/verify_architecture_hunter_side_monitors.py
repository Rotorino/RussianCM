"""Verify both directions and the two occupied pairs of opposed hull faces."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_hunter_side_monitors import targets
from author_redux_coverage import Sources
from hunter_rack_placement import resolve_screen_mounts
from measure_architecture_hunter_transformers import build_context
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(directory,build):
    directory.mkdir(exist_ok=True,parents=True)
    sites = targets()
    art = Sources()
    rows,hashes,removals = [],{},[]
    if build:
        catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
        for model in bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_side_monitors.yml'):
            (directory/(model['id']+'.glb')).write_bytes(bm.glb_bytes(model))
    for path in sorted({r['path'] for r,_ in sites}):
        header,records = scene.read_map(bm.ROOT/path)
        current = [(r,h) for r,h in sites if r['path']==path]
        hosts = {r['uid']:int(next(iter(h['hosts']))) for r,h in current}
        if build:
            build_context(directory,path,header,records,{uid:records[uid] for uid in hosts},catalog)
        for mode in ('region','whole'):
            f = directory/f'{Path(path).stem}-{mode}.glb'
            raw = f.read_bytes()
            hashes[f.name] = sha256(raw).hexdigest()
            nodes,trace = placed_meshes(f)
            solids = {u:exported_solids(raw,{u:n})[u] for u,n in nodes.items()}
            for r,h in current:
                uid = r['uid']
                host = hosts[uid]
                root,wall = nodes[uid],nodes[host]
                east = r['spriteDirectionOverride']=='East'
                assert root['extras']['modelId']=='CMU3DHunterSideMonitor'+r['spriteDirectionOverride']
                x,y = r['position']
                assert root['translation']==[x,0,-y]
                stock = np.asarray(art.frame(SOURCE,'smallmonitor',2 if east else 3))
                py,px = np.where(stock[:,:,3]>0)
                col = px if east else 31-px
                rays = np.c_[(2.5+(col-18)*20/11)/32,1.46+(31-col-py)/32]
                front,paint = trace(root,rays,side=True,lowest=east,highest=not east)
                back,_ = trace(root,rays,side=True,lowest=not east,highest=east)
                assert np.array_equal(paint,stock[py,px]),(uid,int(np.any(paint!=stock[py,px],axis=1).sum()))
                wx,wz,wy = wall['translation']
                support,_ = trace(wall,rays+[y+wy,-wz],side=True,lowest=east,highest=not east)
                assert np.allclose(wx+support,back+x,atol=1e-6,rtol=0)
                assert np.allclose(back+x,h['hullX'],atol=1e-6,rtol=0)
                thick = np.abs(back-front)
                assert np.allclose([thick.min(),thick.max()],[2.5/32,3/32])
                case = solids[uid]
                for other,peer in solids.items():
                    if uid==other:
                        continue
                    span = np.minimum(case[:,None,1],peer[None,:,1])-np.maximum(case[:,None,0],peer[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(uid,other)
                rows.append(dict(path=path,mode=mode,uid=uid,host=host,paintedAndBacked=len(py),
                                 unexported=sorted({n['uid'] for group in r['neighbors'].values()
                                                    for n in group if n['uid'] not in nodes})))
            for removed in set(hosts.values()):
                instances = []
                for uid in (set(hosts)|set(hosts.values()))-{removed}:
                    t = records[uid]['components']['Transform']
                    instances.append(dict(id=uid,prototype=records[uid]['prototype'],matchKind='exact',
                                          modelId=nodes[uid]['extras']['modelId'],position=[*scene.finite_vector(t['pos']),0]))
                resolve_screen_mounts(instances,records,{})
                disabled = sorted(e['id'] for e in instances if e['modelId'] is None)
                assert disabled==sorted(u for u,h in hosts.items() if h==removed)
                removals.append(dict(path=path,mode=mode,hull=removed,disabled=disabled))
    assert len(rows)==20 and len(removals)==16
    assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-side-monitors-review.json').write_text(
        json.dumps(dict(placements=rows,removals=removals,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--build',action='store_true')
    args = parser.parse_args()
    main(args.directory,args.build)
