"""Replay the eight saved storage entities and stock open-state changes through both scene exporters."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image
from author_redux_coverage import Sources

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED
from export_scene import export_region
from wooden_cabinet_states import resolve_mortuary
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_mortuary_underbodies import boxes
from verify_architecture_hunter_shelf_equipment import exported_solids


def sorted_bounds(bounds):
    flat=np.round(bounds.reshape(-1,6),5)
    return flat[np.lexsort(tuple(flat[:,i] for i in reversed(range(6))))]


def main(out, pose_dir):
    out.mkdir(exist_ok=True,parents=True)
    rows=json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    case_ids={r['uid'] for r in rows}
    path,={r['path'] for r in rows}
    header,records=scene.read_map(bm.ROOT/path)
    records={u:r for u,r in records.items() if u in case_ids or 'MapGrid' in r['components'] or 'Map' in r['components']}
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults={r['prototype']:inventory.component_map(resolver.resolve(r['prototype'])) for r in rows}
    models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_mortuary_cases.yml')
    art=Sources()
    rejected=[]
    for model in models:
        definition=defaults[model['referencePrototype']]
        moved=deepcopy(definition['Sprite']['layers'])
        moved[1]['offset']='0,0'
        controls={'shifted tray':{'Sprite':{'layers':moved}},'unknown storage flag':{'EntityStorage':{'open':'true'}},
                  'shifted case':{'Sprite':{'offset':'0,0'}},'unknown appearance':{'Appearance':{'data':{'unknown':1}}}}
        for label,saved in controls.items():
            instance=dict(matchKind='exact',modelId=model['id'])
            assert not resolve_mortuary(instance,model,definition,saved,[]) and instance['modelId'] is None
            rejected.append(dict(model=model['id'],control=label))
    cases=[]
    files={}
    for stage,opened in [('saved',None),('open',True),('reclosed',False)]:
        snapshot=deepcopy(records)
        for uid in case_ids:
            if opened is not None:
                r=snapshot[uid]
                r['components']['EntityStorage']={'type':'EntityStorage','open':opened}
                r['componentTypes']=[*r['componentTypes'],'EntityStorage']
        data=scene.build_scene(header,snapshot,catalog,models,defaults)
        data['map']['path']=path
        data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in case_ids]
        state='sarcophagus0' if opened else 'sarcophagus1'
        for e in data['instances']:
            assert e.get('modelId') and e['matchKind']=='exact' and e.get('spriteState')==state, (e['id'],e.get('unsupportedState'),e.get('matchKind'),e.get('spriteState'))
            assert 'EntityStorage' not in e.get('unappliedStateComponents',[])
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            dest=out/(stage+'-'+mode+'.glb')
            dest.write_bytes(raw)
            files[dest.name]=sha256(raw).hexdigest()
            roots,trace=placed_meshes(dest)
            checked_materials=set()
            assert set(roots)==case_ids
            solids=exported_solids(raw,roots)
            for r in rows:
                uid=r['uid']
                node=roots[uid]
                x,y=r['position']
                dx,dy=np.rint(np.asarray(scene.finite_vector(r['offset']))*32)/32
                actual=sorted_bounds(solids[uid])
                expected=sorted_bounds(boxes(pose_dir/('CMU3DHunterMortuaryCase'+r['direction']+'-'+state+'.glb'))+[x+dx,0,-y-dy])
                # Material cell boundaries may subdivide the same solid.
                contained=((actual[:,None,:3]>=expected[None,:,:3]-.00002) &
                           (actual[:,None,3:]<=expected[None,:,3:]+.00002)).all(axis=2)
                assert contained.any(axis=1).all(),(uid,stage,mode)
                assert np.isclose(np.prod(actual[:,3:]-actual[:,:3],axis=1).sum(),
                                  np.prod(expected[:,3:]-expected[:,:3],axis=1).sum(),rtol=0,atol=.00002)
                if r['direction'] not in checked_materials:
                    reference=Image.new('RGBA',(64,128))
                    src='CMU14/Yautja/Structures/sarcophagus.rsi'
                    direction=int(r['direction']=='North')
                    reference.alpha_composite(art.frame(src,state,direction),dest=(0,32))
                    if opened:
                        tx,ty=scene.finite_vector(r['trayLayer']['offset'])
                        reference.alpha_composite(art.frame(src,'sarcomat',direction),dest=(round(tx*32),32-round(ty*32)))
                    expected_paint=np.asarray(reference).reshape(-1,4)
                    yy,xx=np.indices((128,64))
                    points=np.c_[((xx-31.5)/32).ravel(),((yy-63.5)/32).ravel()]
                    _,paint=trace(node,points,highest=True)
                    mask=expected_paint[:,3]>0
                    assert np.array_equal(paint[:,3],expected_paint[:,3]),(uid,stage,mode,'alpha',np.count_nonzero(paint[:,3]!=expected_paint[:,3]))
                    assert np.array_equal(paint[mask],expected_paint[mask]),(uid,stage,mode,'color',np.count_nonzero((paint[mask]!=expected_paint[mask]).any(axis=1)))
                    checked_materials.add(r['direction'])
                cases.append(dict(uid=uid,stage=stage,mode=mode,state=state,parts=len(actual)))
    (out/'review.json').write_text(json.dumps(dict(path=path,placements=cases,snapshot=files,rejectedControls=rejected),indent=2)+'\n')
    print(len(cases),'saved-position pose checks')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('pose_dir',type=Path)
    main(**vars(p.parse_args()))
