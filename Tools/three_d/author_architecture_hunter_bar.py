"""Hunter bar counters, their worktop juicers and the freestanding processors."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def profile(image,state,direction,batch):
    y,x=np.indices((32,32))
    pixels=np.array(image)
    base=image.getbbox()[3]
    if state=='processor':
        scale=1
        sections=[('hopper',y<12,.24),('controls',y<17,.27),('drive casing',x<16,.245),
                  ('bin',y<29,.21),('foot',y<32,.25)]
    elif state=='juicer1':
        scale=.57
        sections=[('cap',y<6,.066),('chute',y<11,.092),('collar',y<15,.112),
                  ('housing',y<25,.097),('foot',y<32,.106)]
    elif direction:
        scale=.69
        front=x>=16 if direction==2 else x<16
        sections=[('hood',y<8,.103),('tap and spout',front,.089),
                  ('housing',y<24,.116),('drain',y<32,.124)]
    else:
        scale=.61
        sections=[('hood',y<14,.132),('tap bank',y<20,.145),
                  ('recess',y<24,.084),('drain',y<32,.152)]
    width=.74 if state=="processor" else scale
    parts=[]
    for label,mask,depth in sections:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            parts.append(box(label,((l-16)*width/32,-depth,(base-b)*scale/32),
                             ((r-16)*width/32,depth,(base-t)*scale/32),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    assert not pixels[:,:,3].any()
    return dict(parts=parts)


def main():
    rows=json.loads((GENERATED/'architecture-hunter-appliances.json').read_bytes())['placements']
    refs={r['prototype'] for r in rows if 'KitchenReagentGrinder' in r['prototype'] or 'CMDispenser' in r['prototype']}
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    art=Sources()
    batch=SurfaceBatch('hunter_bar','HunterBar','CMU3DHunterBarArt')
    models=[]
    for ref in sorted(refs):
        s=sprites[ref]
        source=s['sprite']
        layer,=s['layers']
        state=layer['state']
        direction=['South','North','East','West'].index(s['overrideDir'])
        dx,dy=[round(float(v)*32)/32 for v in s['offset'].split(',')]
        # Projected height includes the back of the counter. Keep each
        # footprint inside the saved tabletop and clear of the window rail.
        if state=='juicer1':
            dy=min(.26,dy)
        if state.endswith('_dispenser'):
            dy=min(.49 if direction else .235,dy)
        art.frame(source,state,direction)
        meta=art.metadata[source]
        entry=next(e for e in meta['states'] if e['name']==state)
        delays=entry.get('delays',[[1]])[0]
        frames=[profile(art.frame(source,state,direction,i),state,direction,batch) for i in range(len(delays))]
        m=dict(type='cmu3DModel',id='CMU3DHunterBar'+ref.removeprefix('CMUHunterShipPlaced'),
               label='Hunter '+state.replace('_',' '),status='draft',sourcePrototypes=[ref],
               referencePrototype=ref,referenceRsi=source,referenceState=state,referenceDirection=direction,
               sourceDirections=entry.get('directions',1),sourcePinnedFacing=True,sourceSpriteOffset=s['offset'],
               placement='floor' if state=='processor' else 'surface',groundOffset=f'{dx},{dy}',
               parts=frames[0]['parts'],spriteStates={state:dict(delays=delays,frames=frames)},
               description='Original fixed view. Body depth and scale are inferred from adjacent fixtures. Projected back offsets are limited to the visible working surface. Processor width is .74 tile to clear the red window rail.')
        models.append(m)
        batch.credit(source,meta)
    assert len(models)==11
    batch.write(models)


if __name__=='__main__':
    main()
