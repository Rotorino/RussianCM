"""Verify Hunter gallery shields at their saved hull faces in both binary scene exporters."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_architecture_hunter_gallery_shields import relief,SHIELDS,WALL_FACE
from author_redux_coverage import Sources
from export_scene import export_region
from measure_architecture_hunter_gallery import source_points
from planet_placed_glb_check import placed_meshes


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    batch=bm.WORLD_SOURCE/'colony_architecture_hunter_gallery_shields.yml'
    shields=bm.load_models(batch)
    gallery=json.loads((GENERATED/'architecture-hunter-gallery-inventory.json').read_bytes())['mounts']
    mounts=[r for r in gallery if r['state'] in SHIELDS]
    owners={r['prototype'] for r in mounts}
    hosts={s['prototype'] for r in mounts for s in r['hosts']}
    files=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_walls.yml'))
    wall_ids={m['id'] for _,group in files for m in group if hosts.intersection(m.get('sourcePrototypes',[]))}
    models=shields+bm.load_models(parsed_files=files,scene_model_ids=wall_ids)
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defs={ref:inventory.component_map(resolver.resolve(ref)) for ref in owners|hosts}
    art=Sources()
    checks=[]
    for path in sorted({r['path'] for r in mounts}):
        h,records=scene.read_map(bm.ROOT/path)
        records={u:r for u,r in records.items() if r['prototype'] in owners or r['prototype'].startswith(HULL)
                 or 'Map' in r['components'] or 'MapGrid' in r['components']}
        rows=[r for r in mounts if r['path']==path]
        used={r['uid'] for r in rows}|{s['uid'] for r in rows for s in r['hosts']}
        data=scene.build_scene(h,records,catalog,models,defs)
        data['instances']=[e for e in data['instances'] if e['id'] in used]
        data['map']['path']=path
        data['tiles']=[]
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/(Path(path).stem+'-'+mode+'.glb')
            file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            for row in rows:
                uid=row['uid']; n=roots[uid]; dx,dy=row['offset']; wall_row=int(np.floor(dy+.5))
                x,y=row['origin']
                assert n['extras']['matchKind']=='exact' and np.allclose(n['translation'],[x+dx,0,-y-wall_row])
                coords=source_points(0,dy,wall_row)
                z,face=trace(n,coords,front=True,highest=True)
                expected=np.asarray(art.frame(row['source'],row['state'])).reshape(-1,4); mask=expected[:,3]>0
                assert np.array_equal(face[mask],expected[mask]) and not np.any(face[~mask,3])
                assert np.allclose(z[mask],WALL_FACE+relief(row['state']).ravel()[mask]/32)
                back,_=trace(n,coords[mask],front=True,lowest=True)
                hull=np.full(mask.sum(),-np.inf)
                for host in row['hosts']:
                    wall=roots[host['uid']]; delta=np.array(wall['translation'])-n['translation']
                    depth,_=trace(wall,coords[mask]-delta[:2],front=True,highest=True)
                    hull=np.maximum(hull,depth+delta[2])
                contact=np.isclose(back,hull,atol=1e-5)
                assert np.all(hull<back+1e-5) and contact.any(),(path,uid)
                checks.append(dict(path=path,uid=uid,mode=mode,stockPixels=int(mask.sum()),wallContact=int(contact.sum())))
    assert len(checks)==158
    assets={}
    for model in shields:
        raw=bm.glb_bytes(model); file=out/(model['id']+'.glb');file.write_bytes(raw)
        assets[file.name]=sha256(raw).hexdigest()
    (out/'review.json').write_text(json.dumps(dict(snapshot=assets,placements=checks),indent=2)+'\n')
    print(len(shields),'models;',len(checks),'exported placement checks')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
