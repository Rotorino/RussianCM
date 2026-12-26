"""Fit the saved two-tile transformer housing to its existing router and heater banks."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    report=json.loads((GENERATED/'architecture-hunter-transformers.json').read_bytes())
    rows=[r for r in report['placements'] if r['mode']=='region']
    ref,={s['prototype'] for s in rows}
    for r in rows:
        hosts=list(r['sampledSurfaces'].values())
        assert sum(h['topSamples'].get('1.832',0) for h in hosts)==212
        assert sum(h['topSamples'].get('1.351',0) for h in hosts)>=420
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprite=next(p['sprite'] for p in catalog['prototypes'] if p['id']==ref)
    layer,=sprite['layers']
    assert sprite['offset']=='0.5,0.5' and layer['state']=='transformer'
    art=Sources()
    image=np.array(art.frame(sprite['sprite'],layer['state']))
    yy,xx=np.indices((64,64))
    batch=SurfaceBatch('hunter_transformers','HunterTransformers','CMU3DHunterTransformerArt')
    parts=[]
    # Rows 32 and 33 form the return between the higher rear cover and the
    # lower forward cover. Those two rows are above the heater's low edge.
    inner=(xx>=25)&(xx<39)
    zones=[('rear casing',(yy<32)&~inner,1.832,2.005),
           ('rear crosspiece',(yy<32)&inner,1.832,1.985),
           ('casing return',(yy>=32)&(yy<34),1.351,1.985),
           ('forward casing',(yy>=34)&~inner,1.351,1.514),
           ('forward crosspiece',(yy>=34)&inner,1.351,1.494)]
    for label,mask,low,high in zones:
        pixels=image.copy()
        pixels[~mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(pixels)):
            parts.append(box(label,((l-32)/32,(32-b)/32,low),((r-32)/32,(32-t)/32,high),
                             layer['color'],surface=batch.surface(crop),surfaceAxis='XY'))
    model=dict(type='cmu3DModel',id='CMU3DHunterPowerTransformer',label='Hunter power transformer',
               status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=sprite['sprite'],
               referenceState='transformer',referenceDirection=0,sourceDirections=1,
               sourcePinnedFacing=True,sourceSpriteOffset=sprite['offset'],groundOffset=sprite['offset'],
               referenceTint=layer['color'],parts=parts,
               spriteStates={'transformer':dict(delays=[1],frames=[dict(parts=parts)])},
               description='Two joined casing sections rest on the saved routers and heaters. The supports set both lower elevations. Cover thickness, the central return and crosspiece relief are inferred.')
    batch.credit(sprite['sprite'],art.metadata[sprite['sprite']])
    batch.write([model])


if __name__=='__main__':
    main()
