"""Countertop Hunter glasses in their empty pose and the saved vial pouch."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    rows=json.loads((GENERATED/'architecture-hunter-bar-props.json').read_bytes())['placements']
    art=Sources()
    batch=SurfaceBatch('hunter_bar_props','HunterBarProps','CMU3DHunterBarPropArt')
    models=[]
    y,x=np.indices((32,32))
    for ref in sorted({r['prototype'] for r in rows}):
        s=sprites[ref]
        source=s['sprite']
        layer=s['layers'][0]
        state=layer['state']
        tint=layer.get('color','#FFFFFF')
        assert s['overrideDir']=='South'
        image=art.frame(source,state)
        meta=art.metadata[source]
        entry=next(v for v in meta['states'] if v['name']==state)
        offset=s.get('offset','0,0')
        dx,dy=[round(float(v)*32)/32 for v in offset.split(',')]
        pixels=np.array(image)
        base=image.getbbox()[3]
        parts=[]
        if state=='glass_empty':
            assert len(s['layers'])==2 and not s['layers'][1]['visible'] and tint=='#9b1818'
            zones=[('lip',y<11,.056),('heel',y>=22,.048),
                   ('outer wall',(x<13)|(x>=19),.034),('wall return',(x<14)|(x>=18),.048),
                   ('body',y<32,.054)]
            scale=.46
        else:
            assert state=='vial'
            zones=[('fasteners',y<10,.034),('top strap',y<14,.073),('pouch channels',x%4==0,.064),
                   ('pouches',y<22,.085),('base',y<32,.075)]
            scale=.52
        for label,mask,radius in zones:
            zone=pixels.copy()
            zone[~mask]=0
            pixels[mask]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(zone)):
                parts.append(box(label,((l-16)*scale/32,-radius,(base-b)*scale/32),
                                 ((r-16)*scale/32,radius,(base-t)*scale/32),tint,
                                 surface=batch.surface(crop),surfaceAxis='XZ'))
        models.append(dict(type='cmu3DModel',id='CMU3DHunterBarProp'+ref.removeprefix('CMUHunterShipPlaced'),
                           label='Hunter glass' if state=='glass_empty' else 'Hunter vial pouch',status='draft',
                           sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=source,referenceState=state,
                           referenceTint=tint,sourcePinnedFacing=True,referenceDirection=0,sourceDirections=entry.get('directions',1),
                           placement='surface',sourceSpriteOffset=offset,groundOffset=f'{dx},{dy}',
                           parts=parts,spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},
                           description='The close-packed table group sets the inferred scale and depth. Additional visible layers retain the stock sprite.'))
        batch.credit(source,meta)
    assert len(models)==44
    batch.write(models)


if __name__=='__main__':
    main()
