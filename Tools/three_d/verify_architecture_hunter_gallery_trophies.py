"""Replay complete saved gallery overlays, wall/rack attachment and stock painting in both binary exports."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_architecture_hunter_gallery_trophies import SIDE_MOUNTS,prepare
from measure_architecture_hunter_gallery import source_points
from export_scene import export_region
from hunter_rack_placement import FLOOR, SIDES
from planet_placed_glb_check import placed_meshes


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    art,rows,refs,pixels,stacks,_,_=prepare()
    gallery=[]
    for name in ('hunter_gallery_shields','hunter_gallery_trophies'):
        gallery+=bm.load_models(bm.WORLD_SOURCE/('colony_architecture_'+name+'.yml'))
    owners={k for m in gallery for k in m['sourcePrototypes']}
    racks=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_trophy_racks.yml')
    rack_types={m['referencePrototype'] for m in racks}
    hosts={h['prototype'] for r in rows for h in r['hosts']}
    files=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_walls.yml'))
    hosts.add(FLOOR)
    files+=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_deck.yml'))
    models=gallery+racks+bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,group in files for m in group if hosts.intersection(m.get('sourcePrototypes',[]))})
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults={ref:inventory.component_map(resolver.resolve(ref)) for ref in owners|hosts|rack_types}
    checks=[]; problems=[]
    for path in sorted({r['path'] for r in rows}):
        h,recs=scene.read_map(bm.ROOT/path)
        entries=[(i,r) for i,r in enumerate(rows) if r['path']==path and r['prototype'] in owners]
        recs={u:r for u,r in recs.items() if r['prototype'] in owners|rack_types|{FLOOR} or r['prototype'].startswith(HULL)
              or 'Map' in r['components'] or 'MapGrid' in r['components']}
        active={r['uid'] for i,r in entries}|{host['uid'] for i,r in entries for host in r['hosts']}
        rack_ids={u for u,r in recs.items() if r['prototype'] in rack_types}
        def cell(record):
            transform=record['components']['Transform']
            return transform['parent'],scene.finite_vector(transform['pos'])
        raised_cells={cell(r) for r in recs.values() if r['prototype']==FLOOR}
        side_types={m['referencePrototype'] for m in racks if m['id'] in SIDES}
        data=scene.build_scene(h,recs,catalog,models,defaults)
        data['instances']=[e for e in data['instances'] if e['id'] in active|rack_ids]
        data['tiles']=[];data['map']['path']=path
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/(Path(path).stem+'-'+mode+'.glb');file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            for uid in rack_ids:
                record=recs[uid]
                expected=record['prototype'] in side_types and cell(record) in raised_cells
                assert roots[uid]['extras']['modelId'].endswith('RaisedDeck')==expected,(path,uid)
            samples={}; hits=Counter(); count=Counter()
            for i,r in entries:
                uid=r['uid'];node=roots[uid];dx,dy=r['offset']; x,y=r['origin']; wr=r['wallRow']
                side=SIDE_MOUNTS.get(r['prototype'],0)
                assert node['extras']['matchKind']=='exact' and np.allclose(node['translation'],[x+(-side if side else dx),0,-y-wr])
                pts=source_points(0,dy,wr)
                stock=pixels[r['prototype']];mask=stock[:,:,3].ravel()>0
                if side:
                    # Side rays project onto (-Z,Y). Read both painted faces from the aisle.
                    pts[:,0]*=side
                    front,paint=trace(node,pts,side=True,highest=side>0,lowest=side<0)
                    back,_=trace(node,pts,side=True,highest=side<0,lowest=side>0)
                    assert np.array_equal(paint[mask],stock.reshape(-1,4)[mask]) and not paint[~mask,3].any(),(uid,path)
                    backing,=(h for h in r['hosts'] if h['dx']==-side and h['dy']==0)
                    host=roots[backing['uid']]
                    assert np.allclose(host['translation'],node['translation'])
                    surface,_=trace(host,pts[mask],side=True,highest=side>0,lowest=side<0)
                    assert np.allclose(back[mask],surface,atol=1e-5) and np.all(side*(front[mask]-back[mask])>0)
                    hits[i]=int(mask.sum())
                    continue
                front,paint=trace(node,pts,front=True,highest=True);back,_=trace(node,pts,front=True,lowest=True)
                assert np.array_equal(paint[mask],stock.reshape(-1,4)[mask]) and not paint[~mask,3].any(),(uid,path)
                hull=np.full(1024,-np.inf)
                for other in {s['uid'] for s in r['hosts']}|rack_ids:
                    host=roots[other]; delta=np.asarray(host['translation'])-node['translation']
                    if abs(delta[0])>1.06 or abs(delta[2])>1.01:continue
                    z,_=trace(host,pts[mask]-delta[:2],front=True,highest=True)
                    hull[mask]=np.maximum(hull[mask],z+delta[2])
                # Only south-facing supports belonging to the same gallery row can back this display.
                samples[i]=(front.reshape(32,32),back.reshape(32,32),hull.reshape(32,32))
            for (room,*_),stack in stacks.items():
                if room!=path:continue
                underlying=None
                for _,idx,py,px in stack:
                    if idx not in samples:continue
                    f,b,hull=samples[idx]; substrate=hull[py,px] if underlying is None else max(hull[py,px],underlying)
                    gap=b[py,px]-substrate
                    if gap < -1e-4: count[idx,'intrusion']+=1
                    if abs(gap)<1e-4:hits[idx]+=1
                    if underlying is not None: count[idx,'overlaid']+=1
                    assert underlying is None or f[py,px]>underlying,(room,idx,py,px)
                    underlying=f[py,px]
            for i,r in entries:
                rec=dict(path=path,uid=r['uid'],prototype=r['prototype'],mode=mode,stockPixels=int((pixels[r['prototype']][:,:,3]>0).sum()),supportContacts=hits[i],overlaidPixels=count[i,'overlaid'],intrusions=count[i,'intrusion'])
                checks.append(rec)
                if not hits[i] or count[i,'intrusion']:problems.append(rec)
    assets={}
    for model in gallery:
        file=out/(model['id']+'.glb'); raw=bm.glb_bytes(model);file.write_bytes(raw);assets[file.name]=sha256(raw).hexdigest()
    (out/'review.json').write_text(json.dumps(dict(snapshot=assets,placements=checks,problems=problems),indent=2)+'\n')
    print(len(checks),'placed checks;',len(problems),'mounts requiring follow-up')
    if problems: raise ValueError('Unresolved contact. See review.json.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
