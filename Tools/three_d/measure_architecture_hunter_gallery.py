"""Measure the south faces of the actual gallery walls behind each source-painted pixel."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes

CENTER = 1.46


def source_points(dx,dy,wall_row):
    return np.array([(dx+(x-15.5)/32, CENTER+dy-wall_row+(15.5-y)/32)
                     for y in range(32) for x in range(32)])


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    art=Sources()
    inventory_data=json.loads((GENERATED/'architecture-hunter-gallery-inventory.json').read_bytes())
    gallery=inventory_data['mounts']
    racks=[r for r in inventory_data['racks'] if 'PredTrophyVendor' in r['prototype']]
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    hosts={host['prototype'] for row in gallery for host in row['hosts']}
    files=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_walls.yml'))
    models=bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,group in files for m in group
                                                            if hosts.intersection(m.get('sourcePrototypes',[]))})
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models+=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_trophy_racks.yml')
    hosts.update(r['prototype'] for r in racks)
    defaults={r:inventory.component_map(resolver.resolve(r)) for r in hosts}
    reports=[]
    for path in sorted({r['path'] for r in gallery}):
        h,rec=scene.read_map(bm.ROOT/path)
        rec={u:r for u,r in rec.items() if r['prototype'] in hosts or 'Map' in r['components'] or 'MapGrid' in r['components']}
        data=scene.build_scene(h,rec,catalog,models,defaults)
        rows=[r for r in gallery if r['path']==path]
        active={s['uid'] for r in rows for s in r['hosts']}
        local_racks=[r for r in racks if r['path']==path]
        active.update(r['uid'] for r in local_racks)
        data['instances']=[e for e in data['instances'] if e['id'] in active]
        data['map']['path']=path
        data['tiles']=[]
        raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=False)
        file=out/(Path(path).stem+'-wall-region.glb')
        file.write_bytes(raw)
        roots,trace=placed_meshes(file)
        for r in rows:
            dy=r['wallRowHint']
            x,y=r['origin']
            mount_x=x+r['offset'][0]
            near=[k for k in local_racks if abs(k['cell'][0]-mount_x)<=1.01 and
                  abs(k['cell'][1]-y-dy)<.001 and 'Top' not in k['prototype']]
            if near and not any(abs(s['dx']-r['offset'][0])<=.75 for s in r['hosts']):
                dy+=1
            points=source_points(*r['offset'],dy)
            mask=np.asarray(art.frame(r['source'],r['state'])).reshape(-1,4)[:,3]>0
            face=np.full(mask.sum(),-np.inf)
            for s in r['hosts']:
                depth,_=trace(roots[s['uid']],points[mask]-[s['dx'],0],front=True,highest=True)
                depth+=dy-s['dy']
                face=np.maximum(face,depth)
            for k in local_racks:
                xx,yy=k['cell']
                if abs(xx-mount_x)>1.01 or yy+int('Top' not in k['prototype'])!=y+dy:
                    continue
                root=roots[k['uid']]
                offset=np.asarray(root['translation'])-[x,0,-y-dy]
                depth,_=trace(root,points[mask]-offset[:2],front=True,highest=True)
                face=np.maximum(face,depth+offset[2])
            # Each opaque pixel records the first physical support as seen from the room.
            # Run-length pairs keep the reviewed mounting evidence small and diffable.
            from itertools import groupby
            codes=np.where(np.isfinite(face),np.round(np.where(np.isfinite(face),face,0)*10000),-32768).astype(int)
            runs=[[int(v),sum(1 for _ in group)] for v,group in groupby(codes)]
            hull=Counter(str(round(float(v),4)) if np.isfinite(v) else 'open' for v in face)
            reports.append(dict(path=path,uid=r['uid'],prototype=r['prototype'],state=r['state'],wallRow=dy,
                                pixels=int(mask.sum()),hull=dict(hull),supportRuns=runs))
    (out/'wall-contact.json').write_text(json.dumps(reports,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
