"""Compare saved wall-mask poses and the flat shelf knife with the mortuary case meshes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image
import yaml
from author_architecture_hunter_shelf_equipment import profile
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from author_redux_coverage import Sources

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from planet_placed_glb_check import placed_meshes
from scene import finite_vector,read_map
from verify_architecture_hunter_mortuary_underbodies import boxes
from verify_architecture_hunter_shelf_equipment import exported_solids


def overlap(a, b):
    return np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])


def support_margin(lo, hi, center):
    # Convex hull of the disjoint contact rectangles, in saved map coordinates.
    points=sorted({(float(x),float(y)) for a,b in zip(lo,hi)
                   for x in (a[0],b[0]) for y in (a[1],b[1])})
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def chain(sequence):
        result=[]
        for point in sequence:
            while len(result)>=2 and cross(result[-2],result[-1],point)<=0:
                result.pop()
            result.append(point)
        return result[:-1]
    hull=chain(points)+chain(reversed(points))
    return min(cross(a,b,center)/np.linalg.norm(np.subtract(b,a)) for a,b in zip(hull,hull[1:]+hull[:1]))


def spear_mesh(ref, sprite, directory):
    layer, = sprite['layers']
    image = np.asarray(Sources().frame(sprite['sprite'],layer['state']))
    mask = image[:,:,3]>0
    depth = profile(image,.8,2)
    height,width = mask.shape
    parts = []
    tint=np.array(list(bytes.fromhex(layer['color'][1:])),dtype=float)/255
    for z in np.unique(depth[mask]):
        selected = mask & (depth==z)
        tone=np.rint(np.median(image[selected,:3],axis=0)*tint).astype(int)
        rgba=np.zeros_like(image)
        rgba[selected]=255
        for l,t,r,b,_ in opaque_rects(Image.fromarray(rgba)):
            parts.append(box('display relief',((l-width/2)/32,(height/2-b)/32,0),
                             ((r-width/2)/32,(height/2-t)/32,z),'#'+''.join(f'{v:02X}' for v in tone)))
    model=dict(type='cmu3DModel',id='CMU3DHunterMortuaryDisplaySpear',label='Hunter mortuary display spear',
               status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=sprite['sprite'],
               referenceState=layer['state'],referenceDirection=0,sourceDirections=1,sourcePinnedFacing=True,
               referenceTint=layer['color'],sourceSpriteOffset=sprite['offset'],groundOffset=sprite['offset'],
               parts=parts,spriteStates={layer['state']:dict(frames=[dict(parts=parts)],delays=[1])},
               description='Private geometry study. The relief profile is inferred and its material uses the saved layer tint.')
    path=GENERATED.parent/'model-alignment/drafts/hunter_mortuary_display_spear.yml'
    path.write_text(yaml.safe_dump([model],sort_keys=False,width=110),encoding='utf-8')
    loaded,=bm.load_models(path)
    dest=directory/(model['id']+'.glb')
    dest.write_bytes(bm.glb_bytes(loaded))
    return dest


def main(gallery_dir,shelf_dir,case_dir):
    rows=json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    path,={r['path'] for r in rows}
    _,records=read_map(bm.ROOT/path)
    gallery=json.loads((GENERATED/'architecture-hunter-gallery-trophies-review.json').read_bytes())
    shelf=json.loads((GENERATED/'architecture-hunter-shelf-equipment-review.json').read_bytes())
    catalog={r['id']:r for r in json.loads((GENERATED/'all-maps/inventory.json').read_bytes())['prototypes']}
    donors=[m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_shelf_equipment.yml') for m in group]
    spear,=[p for r in rows for p in r['projectedProps'] if p['state']=='spearhunter']
    spear_file=spear_mesh(spear['prototype'],catalog[spear['prototype']]['sprite'],case_dir)
    horizontal_checks=[]
    mask_checks=[]
    for mode in ('region','whole'):
        src=gallery_dir/(Path(path).stem+'-'+mode+'.glb')
        nodes,_=placed_meshes(src)
        for case in rows:
            for prop in case['projectedProps']:
                uid=prop['uid']
                rec=records[uid]
                state=prop['state']
                if state not in ('duelling_knife','spearhunter','pred_mask1_ebony'):
                    continue
                assert rec['prototype']==prop['prototype']
                if state=='pred_mask1_ebony':
                    saved,=[r for r in gallery['placements'] if (r['path'],r['mode'],r['uid'])==(path,mode,uid)]
                    assert saved['supportContacts']==95 and not saved['intrusions']
                    assert np.allclose(nodes[uid].get('rotation',[0,0,0,1]),[0,0,0,1])
                    item=exported_solids(src.read_bytes(),{uid:nodes[uid]})[uid]
                else:
                    sp=catalog[rec['prototype']]['sprite']
                    if state=='spearhunter':
                        mesh=spear_file
                    else:
                        donor=next(m for m in donors if m.get('referenceRsi')==sp['sprite']
                                   and m.get('referenceState')==state and m['referenceDirection']==0)
                        mesh=shelf_dir/(donor['id']+'.glb')
                        assert sha256(mesh.read_bytes()).hexdigest()==shelf['snapshot'][mesh.name]
                    x,y=finite_vector(rec['components']['Transform']['pos'])
                    dx,dy=np.rint(np.array(finite_vector(sp['offset']))*32)/32
                    item=boxes(mesh)+[x+dx,0,-y-dy]
                for pose in ('sarcophagus0','sarcophagus1'):
                    x,y=case['position']
                    dx,dy=np.rint(np.array(finite_vector(case['offset']))*32)/32
                    casing=boxes(case_dir/('CMU3DHunterMortuaryCase'+case['direction']+'-'+pose+'.glb'))+[x+dx,0,-y-dy]
                    spans=overlap(item,casing)
                    if state=='pred_mask1_ebony':
                        dist=np.linalg.norm(np.maximum(-spans,0),axis=2).min()
                        assert dist>0
                        mask_checks.append(dict(case=case['uid'],uid=uid,mode=mode,pose=pose,
                                                wallContacts=saved['supportContacts'],caseClearance=round(float(dist),7)))
                    else:
                        valid=(spans[:,:,0]>1e-6)&(spans[:,:,2]>1e-6)
                        heights=casing[None,:,1,1]-item[:,None,0,1]
                        z=float(heights[valid].max())
                        contact=valid&np.isclose(heights,z,atol=1e-6)
                        actual=item+[0,z,0]
                        assert not (overlap(actual,casing)>1e-6).all(axis=2).any()
                        lo=np.maximum(item[:,None,0],casing[None,:,0])[contact][:,[0,2]]
                        hi=np.minimum(item[:,None,1],casing[None,:,1])[contact][:,[0,2]]
                        center=np.average(item.mean(axis=1),axis=0,weights=np.prod(item[:,1]-item[:,0],axis=1))[[0,2]]
                        margin=support_margin(lo,hi,center)
                        assert margin>0
                        if state=='spearhunter':
                            mask_uid,=[p['uid'] for p in case['projectedProps'] if p['state']=='pred_mask1_ebony']
                            mask=exported_solids(src.read_bytes(),{mask_uid:nodes[mask_uid]})[mask_uid]
                            mask_distance=float(np.linalg.norm(np.maximum(-overlap(actual,mask),0),axis=2).min())
                            assert mask_distance>0
                        else:
                            mask_distance=None
                        horizontal_checks.append(dict(case=case['uid'],uid=uid,pose=pose,height=round(z,7),
                                                 geometry=mesh.stem,state=state,contactArea=round(float(np.prod(hi-lo,axis=1).sum()),8),
                                                 maskClearance=round(mask_distance,6) if mask_distance is not None else None,uniformDensitySupportMargin=round(float(margin),6)))
        if mode=='region':
            regional_props=horizontal_checks.copy()
    assert regional_props==horizontal_checks[len(regional_props):]
    out=dict(path=path,masks=mask_checks,horizontalProps=regional_props,
             note='Mask meshes use the gallery export transforms. The duelling knife reuses an existing mesh. The spear uses an inferred relief mesh with the saved layer tint. Both keep their source offsets. Uniform density is an assumption.')
    (case_dir/'mortuary-props.json').write_text(json.dumps(out,indent=2)+'\n')
    print('Mask clearances',sorted({r['caseClearance'] for r in mask_checks}),'; horizontal props',regional_props)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('gallery_dir','shelf_dir','case_dir'):
        p.add_argument(key,type=Path)
    main(**vars(p.parse_args()))
