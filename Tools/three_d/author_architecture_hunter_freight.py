"""Hunter freight pile and the saved display objects on the three steel cases."""
import json
from collections import defaultdict

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shelf_equipment import profile
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def shell(frame,state,tint,batch):
    steel=state.endswith('_basic')
    wood=state=='densecrate'
    bottom=frame.getbbox()[3]
    y,x=np.indices((32,32))
    pixels=np.array(frame)
    depth=.40 if steel else .34
    step=.04 if steel else .032
    parts=[]
    if steel:
        parts.append(box('steel lid',(-.4375,-depth,16*step),(.4375,depth,17*step),'#4C4B4E'))
        zones=[('upper edge',y==13,.003),('corner rail',(x<7)|(x>=25),.018),
               ('latch',y==22,.012),('case',y<32,0)]
    elif wood:
        zones=[('corner posts',(x<7)|(x>25),.022),('frame rails',(y<7)|((y>13)&(y<18))|(y>=27),.013),
               ('inset boards',y<32,0)]
    else:
        zones=[('binding',((x>=13)&(x<=15))|((y>=12)&(y<=14)),.021),
               ('end plates',(y<7)|(y>=24),.01),('panels',y<32,0)]
    for label,mask,relief in zones:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            rear=-depth if steel and label=='upper edge' else depth
            parts.append(box(label,((l-16)/32,-depth-relief-.001,(bottom-b)*step),
                             ((r-16)/32,rear,(bottom-t)*step),tint,
                             surface=batch.surface(crop),surfaceAxis='XZ'))
    return parts


def prop(frame,state,tint,batch):
    pixels=np.asarray(frame)
    scale=.31 if state=='falcon_drone' else .28
    heights=profile(pixels,.85 if state=='falcon_drone' else .32,2 if state=='falcon_drone' else .75)
    parts=[]
    low=0
    for h in np.unique(heights[pixels[:,:,3]>0]):
        region=pixels.copy()
        region[heights<h]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            parts.append(box('display relief',((l-16)*scale/32,(16-b)*scale/32,float(low)),
                             ((r-16)*scale/32,(16-t)*scale/32,float(h)),tint,
                             surface=batch.surface(crop),surfaceAxis='XY'))
        low=h
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-hunter-freight.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    refs={r['prototype'] for r in rows}
    items={n['prototype'] for r in rows for n in r['neighbors'] if n['delta']==[0,0]
           and n['prototype'].startswith('CMUHunterShipPlacedCMUYautja')}
    assert len(items)==8
    art=Sources()
    batch=SurfaceBatch('hunter_freight','HunterFreight','CMU3DHunterFreightArt')
    groups=defaultdict(list)
    for ref in sorted(refs|items):
        s=sprites[ref]
        layer,=s['layers']
        assert s['overrideDir']=='South'
        groups[s['sprite'],layer['state'],layer.get('color','#FFFFFF'),s.get('offset','0,0')].append(ref)
    models=[]
    for (source,state,tint,offset),group in groups.items():
        image=art.frame(source,state)
        entry=next(v for v in art.metadata[source]['states'] if v['name']==state)
        assert 'delays' not in entry
        display=group[0] in items
        parts=(prop if display else shell)(image,state,tint,batch)
        assert len(parts)<=128,(state,len(parts))
        suffix=group[0].split('Offset')[-1] if display else ''
        model=dict(type='cmu3DModel',id='CMU3DHunterFreight'+state.title().replace('_','')+suffix,
                   label='Hunter freight '+state,status='draft',sourcePrototypes=group,
                   referencePrototype=group[0],referenceRsi=source,referenceState=state,referenceDirection=0,
                   sourceDirections=entry.get('directions',1),sourcePinnedFacing=True,referenceTint=tint,
                   sourceSpriteOffset=offset,parts=parts,spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},
                   description='Saved static case or independent display item. Depth, relief, lid height and prop scale are inferred from the saved display.')
        if display:
            model.update(placement='surface',groundOffset=','.join(str(round(float(n)*32)/32) for n in offset.split(',')))
        if state=='secure_crate_strapped':
            model.update(placement='surface',description='Shared recycler crate. The rack version uses the same inferred .702 depth and follows the top shelf. The separate floor unit retains its saved pivot.')
        if state.endswith('_basic'):
            model['supportSurfaces']=['steel lid']
        models.append(model)
        batch.credit(source,art.metadata[source])
    assert len(models)==12
    batch.write(models)


if __name__=='__main__':
    main()
