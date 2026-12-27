"""Build the ten paired stone plinths and ancient sarcophagi on Hunter lower."""
import json
from collections import defaultdict

import numpy as np
from PIL import Image

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from measure_architecture_hunter_coffin_deck import P,DIRECTIONS,MAP

PLINTH = .30


def top_profile(image,state):
    y,x=np.indices((64,64))
    ys,xs=np.where(image[:,:,3]>0)
    # The outer iron/stone frame, inset cover and central figure have distinct depths.
    dist=np.minimum.reduce([x-xs.min(),xs.max()-x,y-ys.min(),ys.max()-y])
    if state=='ancient_coffin_base':return np.full_like(x,PLINTH,dtype=float)
    return np.select([dist<=1,dist<=3,dist<=6],[.67,.72,.685],default=.755)


def main():
    art=Sources(); batch=SurfaceBatch('hunter_ancient_coffins','HunterAncientCoffins','CMU3DHunterCoffinArt')
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    floors=defaultdict(list)
    for row in json.loads((GENERATED/'architecture-hunter-coffin-deck.json').read_bytes()):
        floors[row['prototype']].append(np.repeat([v for v,n in row['supportRuns']],[n for v,n in row['supportRuns']])/100000)
    # Adjacent south-facing plinths share one source-painted border column.
    # Split that joint vertically so the later stock border covers the earlier one.
    refs={r['id']:r for r in catalog['prototypes']}
    _,records=scene.read_map(bm.ROOT/MAP)
    projected=defaultdict(list)
    for uid,record in records.items():
        ref=record['prototype']
        if ref not in floors:continue
        sp=refs[ref]['sprite'];dyx=scene.finite_vector(sp['offset'])
        x,y=scene.finite_vector(record['components']['Transform']['pos'])
        im=np.array(art.frame(sp['sprite'],sp['layers'][0]['state'],DIRECTIONS[sp['overrideDir']]))
        for py,px in zip(*np.where(im[:,:,3]>0)):
            projected[round((x+dyx[0])*32)+px,round((y+dyx[1])*32)-py].append((uid,ref,py,px))
    lips=defaultdict(list)
    for layers in projected.values():
        if len(layers)>1:
            lower,upper=sorted(layers)
            for which,(_,ref,yy,xx) in enumerate((lower,upper)):lips[ref].append((which,yy,xx))
    models=[]
    for proto in catalog['prototypes']:
        ref=proto['id']
        if not ref.startswith(P):continue
        s=proto['sprite']; state=s['layers'][0]['state'];d=DIRECTIONS[s['overrideDir']]
        assert len(s['layers'])==1 and 'EntityStorage' not in proto['components']
        image=np.array(art.frame(s['sprite'],state,d)); assert image.shape==(64,64,4)
        mask=image[:,:,3]>0
        bottom=np.full((64,64),PLINTH)
        base=state=='ancient_coffin_base'
        if base: bottom[mask]=np.maximum.reduce(floors[ref])
        top=top_profile(image,state);parts=[]
        for above,iy,ix in lips[ref]:
            if above:bottom[iy,ix]=PLINTH-.025
            else:top[iy,ix]=PLINTH-.025
        for lo,hi in sorted(set(zip(bottom[mask],top[mask]))):
            layer=image.copy();layer[(bottom!=lo)|(top!=hi)]=0;texture=Image.fromarray(layer)
            for x0 in (0,32):
                for y0 in (0,32):
                    for l,t,r,b,crop in opaque_rects(texture.crop((x0,y0,x0+32,y0+32))):
                        parts.append(box('stepped stone plinth' if base else 'carved sarcophagus',
                                         ((x0+l-32)/32,(32-y0-b)/32,lo),((x0+r-32)/32,(32-y0-t)/32,hi),
                                         '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        assert len(parts)<=128,(ref,len(parts))
        meta=next(v for v in art.metadata[s['sprite']]['states'] if v['name']==state)
        assert meta['directions']==4 and not meta.get('delays')
        ground=s['offset']
        if base and s['overrideDir']=='South':
            # Retain the serialized offset for sprite matching. The actual plinth
            # edges and the saved interlocking lips sit on the 32-pixel grid.
            ground=','.join(f'{round(v*32)/32:g}' for v in scene.finite_vector(ground))
        models.append(dict(type='cmu3DModel',id='CMU3DGallery'+ref,label='Hunter sarcophagus plinth' if base else 'Hunter ancient sarcophagus',
                           status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=s['sprite'],referenceState=state,
                           referenceDirection=d,sourceDirections=4,sourcePinnedFacing=True,sourceSpriteOffset=s['offset'],
                           groundOffset=ground,parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                           description='The separate carved sarcophagus and stone plinth retain their saved offsets and headings. The plinth underside follows the measured deck and trim. Plinth height, case depth and lid relief are inferred.'))
        if ref.endswith('AncientCoffinBaseSouthOffset15x1'):
            # The southwest hull hides column 0 in rows 49..63 in the captured
            # stock scene. Keep that column in the ordinary unmounted model.
            original, = [p for p in parts if p['min']=='-1, -1, 0' and p['max']=='0, -0.53125, 0.3']
            inset=box('stone cut to hull corner',(-31/32,-1,0),(0,-17/32,PLINTH),'#FFFFFF',
                      surface=batch.surface(Image.fromarray(image).crop((1,49,32,64))),surfaceAxis='XY')
            fitted=[inset if p is original else p for p in parts]
            models.append({**models[-1],'id':models[-1]['id']+'HullCorner','sourcePrototypes':[],
                           'parts':fitted,'spriteStates':{state:dict(frames=[dict(parts=fitted)],delays=[1])},
                           'description':'Fitted stone corner under the adjoining Hunter hull. The complete painted edge is used when that hull is absent.'})
        batch.credit(s['sprite'],art.metadata[s['sprite']])
    batch.write(models)
    print(len(models),'static sarcophagus and plinth prototypes')


if __name__=='__main__':
    main()
