"""Replay the four fitted stone bases with their coffins, lower-deck trim and hull."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_redux_coverage import Sources
from export_scene import export_region
from hunter_rack_placement import PLINTH
from measure_architecture_hunter_coffin_deck import MAP
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    header,records=scene.read_map(bm.ROOT/MAP)
    models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_ancient_coffins.yml')
    plinth_ids={m['id'] for m in models if m.get('sourcePrototypes') and m['referenceState']=='ancient_coffin_base' and m['referenceDirection']==0}
    lookup={ref:m for m in models for ref in m.get('sourcePrototypes',[])}
    targets={k for k,v in records.items() if v['prototype'] in lookup and lookup[v['prototype']]['id'] in plinth_ids}
    assert targets=={103338,103339,103340,103341}
    centers=np.array([scene.finite_vector(records[k]['components']['Transform']['pos']) for k in targets])
    nearby={k for k,v in records.items() if 'pos' in v['components'].get('Transform',{}) and
            np.any(np.max(np.abs(centers-scene.finite_vector(v['components']['Transform']['pos'])),axis=1)<=2.5)}
    refs={records[k]['prototype'] for k in nearby}
    for source in ('hunter_deck','walls'):
        files=list(bm.model_files(bm.WORLD_SOURCE/('colony_architecture_'+source+'.yml')))
        models+=bm.load_models(parsed_files=files,scene_model_ids={
            m['id'] for _,group in files for m in group if refs.intersection(m.get('sourcePrototypes',[]))})
    bound={ref for m in models for ref in m.get('sourcePrototypes',[])}
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defs=furniture_defaults(refs&bound,catalog)
    # Preserve adjacent walls outside the test neighborhood for connected corner variants.
    subset={k:v for k,v in records.items() if k in nearby and v['prototype'] in bound or
            v['prototype'].startswith(HULL) or {'Map','MapGrid'} & v['components'].keys()}
    art=Sources()
    checks=[]
    hashes={}
    yy,xx=np.indices((64,64))
    points=np.c_[((xx-31.5)/32).ravel(),((yy-31.5)/32).ravel()]
    for stage in ('saved','without-corner-wall'):
        snapshot={k:v for k,v in subset.items() if k!=104533 or stage=='saved'}
        data=scene.build_scene(header,snapshot,catalog,models,defs)
        data['tiles']=[]
        data['map']['path']=MAP
        data['instances']=[e for e in data['instances'] if e['id'] in nearby and e.get('modelId')]
        for mode in ('region','whole'):
            binary,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/(stage+'-'+mode+'.glb')
            file.write_bytes(binary)
            hashes[file.name]=sha256(binary).hexdigest()
            nodes,trace=placed_meshes(file)
            walls={k for k in nodes if records[k]['prototype'].startswith(HULL)}
            solids={k:exported_solids(binary,{k:nodes[k]})[k] for k in targets|walls}
            for uid in sorted(targets):
                root=nodes[uid]
                model=lookup[records[uid]['prototype']]
                clipped=uid==103340 and stage=='saved'
                assert root['extras']['modelId']==model['id']+('HullCorner' if clipped else '')
                expected=np.array(art.frame(model['referenceRsi'],model['referenceState'],model['referenceDirection']))
                if clipped:
                    expected[49:,0]=0
                x,h,z=root['translation']
                pivot=scene.finite_vector(records[uid]['components']['Transform']['pos'])
                aligned=np.rint(np.array(scene.finite_vector(model['sourceSpriteOffset']))*32)/32
                assert np.allclose([x,-z],pivot+aligned,atol=1e-7,rtol=0)
                top,paint=trace(root,points,highest=True)
                mask=expected[:,:,3].ravel()>0
                assert np.array_equal(paint[mask],expected.reshape(-1,4)[mask]) and not paint[~mask,3].any()
                for w in walls:
                    a,b=solids[uid],solids[w]
                    spans=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
                    assert not (spans>1e-6).all(axis=2).any(),(uid,w,stage,mode)
                if clipped:
                    corner=nodes[104533]
                    tx,th,tz=corner['translation']
                    hidden=points[(xx.ravel()==0)&(yy.ravel()>=49)]
                    wall_height,wall_color=trace(corner,hidden+[x-tx,z-tz],highest=True)
                    assert np.all((wall_height+th>.30)&(wall_color[:,3]==255))
                lower,_=trace(root,points,lowest=True)
                deck=np.zeros(len(points))
                supported_coffins={}
                for k,n in nodes.items():
                    if k==uid or k in walls:
                        continue
                    tx,th,tz=n['translation']
                    if max(abs(x-tx),abs(z-tz))>2.2:
                        continue
                    local=points+[x-tx,z-tz]
                    base=lookup.get(records[k]['prototype'])
                    if base and base['referenceState']!='ancient_coffin_base':
                        underside,_=trace(n,local,lowest=True)
                        contact=np.isclose(underside+th,top+h,atol=1e-6)&mask
                        if contact.any():
                            supported_coffins[k]=int(contact.sum())
                    else:
                        surface,_=trace(n,local,highest=True)
                        below=(surface+th<=lower+h+1e-6)
                        deck[below]=np.maximum(deck[below],surface[below]+th)
                contact=int((np.isclose(deck,lower+h,atol=1e-6)&mask).sum())
                assert supported_coffins and contact>0
                checks.append(dict(path=MAP,uid=uid,stage=stage,mode=mode,model=root['extras']['modelId'],
                                   removedHullHiddenPixels=15 if clipped else 0,hullIntersections=0,
                                   stockPixels=int(mask.sum()),deckContactPixels=contact,coffinContactPixels=supported_coffins))
    compare=lambda mode:[r|{'mode':''} for r in checks if r['mode']==mode]
    assert compare('region')==compare('whole')
    for uid in targets:
        saved,removed=[r for r in compare('region') if r['uid']==uid]
        assert saved['coffinContactPixels']==removed['coffinContactPixels']
    for m in models:
        if m['id'] in plinth_ids or m['id']==PLINTH+'HullCorner':
            binary=bm.glb_bytes(m)
            file=out/(m['id']+'.glb')
            file.write_bytes(binary)
            hashes[file.name]=sha256(binary).hexdigest()
    (out/'review.json').write_text(json.dumps(dict(placements=checks,snapshot=hashes),indent=2)+'\n')
    print(len(checks),'placed checks;',len(hashes),'assets')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
