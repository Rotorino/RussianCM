"""Pinned Hunter table settings. Reuse stock item ordering for actual stacked contacts."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shelf_equipment import profile
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    rows=json.loads((GENERATED/'architecture-hunter-place-settings.json').read_bytes())['placements']
    refs={r['prototype'] for r in rows if any(n['delta']==[0,0] and 'TableReinforced' in n['prototype']
                                             for n in r['neighbors'])}
    assert len(refs)==38 and sum(r['prototype'] in refs for r in rows)==56
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    art=Sources()
    batch=SurfaceBatch('hunter_settings','HunterSettings','CMU3DHunterSettingsArt')
    models=[]
    sizes={'tray':(.60,.9,.52),'plate':(.62,.9,.46),'fork':(.43,.28,.46),
           'spoon':(.43,.35,.58),'knife':(.41,.32,.62),
           'xenomeatpie':(.56,1.1,2.4),'xenobreadslice':(.58,.68,1.35)}
    for ref in sorted(refs):
        s=sprites[ref]
        source=s['sprite']
        layer,=s['layers']
        state=layer['state']
        tint=layer.get('color','#FFFFFF')
        assert s['overrideDir']=='South'
        pixels=np.array(art.frame(source,state))
        meta=art.metadata[source]
        entry=next(v for v in meta['states'] if v['name']==state)
        offset=s.get('offset','0,0')
        dx,dy=[round(float(v)*32)/32 for v in offset.split(',')]
        # The kitchen tray art is painted low in the sprite. Register its
        # low front edge above the counter instead of inside the window rail.
        if state=='tray' and source.endswith('/kitchen_tools.rsi'):
            dy+=.078125
        scale,edge,center=sizes[state]
        # The 0x4 serving tray must carry both outside glass columns at
        # x=+/-8 px on a level deck. The other dishes have raised edges.
        serving=ref.endswith('FoodPlateTraySouthOffset0x4')
        width=.78 if serving else scale
        heights=profile(pixels,edge,edge if serving else center)
        parts=[]
        for h in np.unique(heights[pixels[:,:,3]>0]):
            region=pixels.copy()
            region[heights!=h]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
                parts.append(box(state,((l-16)*width/32,(16-b)*scale/32,0),
                                 ((r-16)*width/32,(16-t)*scale/32,float(h)),tint,
                                 surface=batch.surface(crop),surfaceAxis='XY'))
        assert len(parts)<=128
        models.append(dict(type='cmu3DModel',id='CMU3DHunterShelfSetting'+ref.removeprefix('CMUHunterShipPlaced'),
                           label='Hunter table '+state,status='draft',sourcePrototypes=[ref],
                           referencePrototype=ref,referenceRsi=source,referenceState=state,
                           referenceTint=tint,sourcePinnedFacing=True,referenceDirection=0,sourceDirections=entry.get('directions',1),
                           placement='surface',sourceSpriteOffset=offset,groundOffset=f'{dx},{dy}',
                           parts=parts,spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},
                           description='Pinned tabletop art. The serving tray uses a level deck across both outer glass columns. Kitchen trays shift 2.5 source pixels toward the back of the counter. Rim, well, utensil relief and scale are inferred from the saved cutlery and stacked table settings.'))
        batch.credit(source,meta)
    batch.write(models)


if __name__=='__main__':
    main()
