"""Verify original front paint, hull contact and wall removal on every isolated screen."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED,HULL
from hunter_rack_placement import GLASS,GLASS_SCREEN,SCREEN_HULLS
from author_architecture_hunter_wall_screens import isolated_families
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out,grouped=False):
    out.mkdir(exist_ok=True,parents=True)
    targets=[(r,h) for family in isolated_families().values() for r,h in family]
    survey=json.loads((GENERATED/'architecture-hunter-screen-mounts.json').read_bytes())
    pads={(r['path'],r['uid']):r for r in survey['placements'] if r['mode']=='region'}
    if grouped:
        inventory=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
        faces=json.loads((GENERATED/'architecture-hunter-south-screen-faces.json').read_bytes())['placements']
        rows={(r['path'],r['uid']):r for r in inventory}
        targets=[(rows[h['path'],h['uid']],h) for h in faces if h['mode']=='region']
    owners={r['prototype'] for r,h in targets}
    host_refs={n['prototype'] for r,h in targets for n in r['neighbors']['paintedCenter'] if n['uid'] in h['candidateHulls']}
    if grouped:
        host_refs.update(SCREEN_HULLS)
        host_refs.add(GLASS)
    files=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_walls.yml'))
    models=bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,group in files for m in group
                         if host_refs.intersection(m.get('sourcePrototypes',[]))})
    if grouped:
        models+=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_red_hunter_glazing.yml',scene_model_ids={'CMU3DHunterRedGlassEast'})
    screens=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_wall_screens.yml')
    if grouped:
        screens+=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_screen_groups.yml')
    models.extend(screens)
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults=furniture_defaults(owners|host_refs,catalog)
    art=Sources()
    checks=[]
    hashes={}
    for path in sorted({r['path'] for r,h in targets}):
        rows=[(r,h) for r,h in targets if r['path']==path]
        header,records=scene.read_map(bm.ROOT/path)
        uids={r['uid'] for r,h in rows}
        hull_ids={u for _,h in rows for u in h['candidateHulls']}
        panes=set()
        if grouped:
            for k,v in records.items():
                if v['prototype'] not in SCREEN_HULLS|{GLASS}:
                    continue
                transform=v['components']['Transform']
                hx,hy=scene.finite_vector(transform['pos'])
                if any(r['savedGrid']==transform['parent'] and abs(hx-r['position'][0])<=1 and
                       abs(hy-r['position'][1])<=1 for r,_ in rows):
                    (panes if v['prototype']==GLASS else hull_ids).add(k)
        neighborhood={k:v for k,v in records.items() if k in uids|panes or v['prototype'].startswith(HULL) or
                      {'Map','MapGrid'} & v['components'].keys()}
        for stage in (('saved','without-hulls','without-glass') if panes else ('saved','without-hulls')):
            removed=hull_ids if stage=='without-hulls' else panes if stage=='without-glass' else set()
            snapshot={k:v for k,v in neighborhood.items() if k not in removed}
            data=scene.build_scene(header,snapshot,catalog,models,defaults)
            selected=[e for e in data['instances'] if e['id'] in uids]
            assert {e['id'] for e in selected}==uids
            if stage=='without-hulls':
                assert all(e['matchKind']=='unmapped' and not e['modelId'] and 'no matching hull' in e['unsupportedState'] for e in selected)
                continue
            assert all(e.get('matchKind')=='exact' and e.get('modelId') for e in selected)
            if stage=='without-glass':
                assert all(e['modelId']!=GLASS_SCREEN+'Glass' for e in selected)
                continue
            if grouped:
                assert {e['id'] for e in selected if e['modelId']==GLASS_SCREEN+'Glass'}==({203766} if path.endswith('/huntership.yml') else set())
            data['map']['path']=path
            data['tiles']=[]
            data['instances']=[e for e in data['instances'] if e['id'] in uids|hull_ids|panes]
            for mode in ('region','whole'):
                raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
                file=out/(Path(path).stem+'-'+mode+'.glb')
                file.write_bytes(raw)
                hashes[file.name]=sha256(raw).hexdigest()
                nodes,trace=placed_meshes(file)
                assert set(nodes)==uids|hull_ids|panes
                solids={u:exported_solids(raw,{u:n})[u] for u,n in nodes.items()} if grouped else {}
                for row,h in rows:
                    uid=row['uid']
                    host,=map(int,pads[path,uid]['padHullPixels'])
                    root,wall=nodes[uid],nodes[host]
                    yy,xx=np.indices((32,32))
                    dx,dy=row['spriteOffset']
                    center=h['centerElevation']+round(32*dy)/32-dy
                    points=np.c_[((xx-15.5)/32).ravel(),(center+(15.5-yy)/32).ravel()]
                    assert abs(root['translation'][0]-row['position'][0]-round(32*dx)/32)<1e-6
                    front,rgba=trace(root,points,front=True,highest=True)
                    back,_=trace(root,points,front=True,lowest=True)
                    stock=np.asarray(art.frame(SOURCE,h['state'])).reshape(-1,4)
                    mask=stock[:,3]>0
                    assert np.array_equal(rgba[mask],stock[mask]) and not rgba[~mask,3].any(),(uid,mode)
                    delta=np.array(wall['translation'])-root['translation']
                    surface,_=trace(wall,points-delta[:2],front=True,highest=True)
                    contact=mask
                    if grouped and root['extras']['modelId'].startswith('CMU3DHunterGroup'):
                        l,t,r,b=survey['commonByPrototype'][row['prototype']]['pixelEdges']
                        contact=((xx>=l)&(xx<r)&(yy>=t)&(yy<b)).ravel()
                    assert np.allclose(back[contact],surface[contact]+delta[2],atol=1e-6) and np.all(front[mask]>back[mask])
                    if grouped:
                        a=solids[uid]
                        for other,bounds in solids.items():
                            if other==uid or np.any(a[:,1].max(axis=0)<=bounds[:,0].min(axis=0)+1e-6) or np.any(bounds[:,1].max(axis=0)<=a[:,0].min(axis=0)+1e-6):
                                continue
                            spans=np.minimum(a[:,None,1],bounds[None,:,1])-np.maximum(a[:,None,0],bounds[None,:,0])
                            assert not (spans>1e-6).all(axis=2).any(),(path,uid,other,mode)
                    # Regional and whole GLBs may batch the same cuboids differently.
                    # Decode each wall separately so a connected variant cannot reuse its neighbor's buffers.
                    boxes=exported_solids(raw,{uid:root,host:wall})
                    a,b=boxes[uid],boxes[host]
                    spans=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
                    assert not (spans>1e-6).all(axis=2).any()
                    checks.append(dict(path=path,uid=uid,host=host,mode=mode,state=h['state'],stockPixels=int(mask.sum()),contactPixels=int(contact.sum()),
                                       thicknessRange=[round(float(v),6) for v in (np.min(front[mask]-back[mask]),np.max(front[mask]-back[mask]))]))
                    if not grouped:
                        checks[-1]['stockAndContactPixels']=checks[-1].pop('stockPixels')
                        del checks[-1]['contactPixels']
    for model in screens:
        binary=bm.glb_bytes(model)
        file=out/(model['id']+'.glb')
        file.write_bytes(binary)
        hashes[file.name]=sha256(binary).hexdigest()
    normalized=lambda mode:[r|{'mode':''} for r in checks if r['mode']==mode]
    assert normalized('region')==normalized('whole') and len(checks)==(114 if grouped else 28)
    (out/'review.json').write_text(json.dumps(dict(placements=checks,snapshot=hashes,withoutHulls=len(targets),
        note='Complete source front paint and physical back contact. Elevation and housing thickness are inferred.'),indent=2)+'\n')
    print(len(checks),'screen/hull joints;',len(targets),'missing-hull fallbacks')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--grouped',action='store_true')
    args=parser.parse_args()
    main(args.out,args.grouped)
