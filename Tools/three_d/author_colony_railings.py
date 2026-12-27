"""Build fixture-mounted station guardrails and the moving Mohawk ramp railings."""
from copy import deepcopy
import json

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver,component_map,load_prototypes


def main():
    batch=SurfaceBatch('railings','ColonyRailings','CMU3DGuardrailSkin')
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models=[]
    for ref in ('Railing','RailingCorner','RailingCornerSmall','CMUMohawkMidwayRampRailing','CMUMohawkOmahaRampRailing'):
        c=component_map(resolver.resolve(ref))
        sprite=c['Sprite']
        rsi=sprite['sprite']
        f=bm.resource_file(rsi)
        meta=json.loads((f/'meta.json').read_text(encoding='utf-8-sig'))
        states={v['name']:v for v in meta['states']}
        batch.credit(rsi,meta)
        owner=c.get('RequisitionsRailing')
        base=owner['loweredState'] if owner else sprite['state']
        poses=[base] if not owner else [owner[key+'State'] for key in ('lowered','raised','lowering','raising')]
        names=['CMU3DGuardrail'+ref+end for end in ('South','North','East','West')]
        for d,uid in enumerate(names):
            anim={}
            for state in poses:
                desc=states[state]
                assert desc['directions']==4
                delays=desc.get('delays',[[1]]*4)
                assert all(a==delays[0] for a in delays)
                sheet=Image.open(f/(state+'.png')).convert('RGBA')
                w,h=meta['size']['x'],meta['size']['y']
                def source(direction,frame):
                    i=direction*len(delays[0])+frame
                    x,y=i%(sheet.width//w)*w,i//(sheet.width//w)*h
                    return sheet.crop((x,y,x+w,y+h))
                frames=[]
                for i in range(len(delays[0])):
                    parts=[]
                    if not owner:
                        art=source(d,i)
                        for l,t,r,b,crop in opaque_rects(art):
                            parts.append(box(f'handhold {l}.{t}',(l/32-.5,.5-b/32,.83),
                                (r/32-.5,.5-t/32,.95),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
                        # Uprights stand inside the original footprint. Each 8px
                        # end/corner block gets one post, and nothing fills the span.
                        for col in (0,3):
                            for row in (0,3):
                                cell=art.crop((col*8,row*8,col*8+8,row*8+8))
                                if not cell.getbbox():
                                    continue
                                alpha=cell.getchannel('A')
                                candidates=[(-size,(x+size/2-4)**2+(y+size/2-4)**2,x,y)
                                    for size in (3,2,1) for x in range(9-size) for y in range(9-size)
                                    if alpha.crop((x,y,x+size,y+size)).getextrema()[0]==255]
                                if not candidates:
                                    continue
                                negative_size,_,x,y=min(candidates)
                                size=-negative_size
                                rgb=cell.getpixel((x+size//2,y+size//2))[:3]
                                x,y=col*8+x,row*8+y
                                parts.append(box('upright',(x/32-.5,.5-(y+size)/32,0),
                                    ((x+size)/32-.5,.5-y/32,.83),'#%02X%02X%02X'%rgb))
                    else:
                        front=source(1 if d==1 else 0,i)
                        if d==1:
                            front=front.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                        l,t,r,b=front.getbbox()
                        art=front.crop((0,t,w,b))
                        for l0,t0,r0,b0,crop in opaque_rects(art):
                            parts.append(box(f'lifting rail {l0}.{t0}',(l0/32-.5,-.50,(art.height-b0)*.052),
                                (r0/32-.5,-.345,(art.height-t0)*.052),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
                        if d in (2,3):
                            top=source(d,i).crop((0,32,32,64))
                            top=top.transpose(Image.Transpose.ROTATE_270 if d==2 else Image.Transpose.ROTATE_90)
                            for x in range(32):
                                column=art.crop((x,0,x+1,art.height)).getbbox()
                                if column is None:
                                    continue
                                z=(art.height-column[1])*.052
                                for _,yt,_,yb,crop in opaque_rects(top.crop((x,0,x+1,32))):
                                    parts.append(box(f'cap {x}.{yt}',(x/32-.5,.5-yb/32,z),
                                        ((x+1)/32-.5,.5-yt/32,z+.002),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
                    assert 0<len(parts)<=128
                    frames.append(dict(parts=parts))
                anim[state]=dict(frames=frames,delays=delays[d])
            m=dict(type='cmu3DModel',id=uid,label=ref+' railing',status='draft',sourcePrototypes=[ref] if d==0 else [],
                referencePrototype=ref,referenceRsi=rsi,referenceState=base,referenceDirection=d,sourceDirections=4,
                directionalModels=names,useEntityRotation=True,parts=deepcopy(anim[base]['frames'][0]['parts']),
                description='Source handhold and openings above the original edge footprint. Upright heights are inferred.')
            if owner:
                assert sprite['offset']=='0,0.5' and sprite['noRot']
                m.update(spriteStates=anim,sourceSpriteOffset='0, 0.5',groundOffset='0, 0',
                    description='The native requisitions railing layer selects lowered, raised and both transition '
                                'strips. The 32px transparent padding and source offset set the sill at the fixture.')
            else:
                m['yawOffset']=(0,-180,-90,90)[d]
            models.append(m)
    batch.write(models)
    print(len(models),'rail poses;',len(batch.entries),'source crops')


if __name__=='__main__':
    main()
