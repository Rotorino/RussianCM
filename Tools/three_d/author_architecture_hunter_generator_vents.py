"""Fit twelve saved generator grilles to the router shoulders and transformer cover."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    survey=json.loads((GENERATED/'architecture-hunter-generator-vents.json').read_bytes())
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    original=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())
    placements={(s['path'],s['uid']):s for s in original['placements']}
    refs={placements[s['path'],s['uid']]['prototype'] for s in survey['placements']}
    assert len(refs)==4
    batch=SurfaceBatch('hunter_generator_vents','HunterGeneratorVents','CMU3DHunterGeneratorVentArt')
    art=Sources()
    models=[]
    yy,xx=np.indices((32,32))
    for ref in sorted(refs):
        sprite=sprites[ref]
        layer,=sprite['layers']
        assert sprite['overrideDir']=='North' and layer=={'state':'terminal','color':'#c0baae'}
        image=np.array(art.frame(sprite['sprite'],'terminal',1))
        dx,dy=(round(32*float(v)) for v in sprite['offset'].split(','))
        forward=dy==-21
        assert dy in (-21,-3) and dx in (-7,6)
        base,top=(1.832,1.965) if forward else (1.514,1.832)
        split=(base+top)/2
        # Adjacent grilles overlap a single side column. Their stepped rims
        # meet on one plane. The forward pair bears on the rear lips at 1.832.
        rim=(xx==(25 if dx==6 else 6)) & (yy>=5) & (yy<=21)
        inner=(xx>=10)&(xx<22)&(yy>=9)&(yy<=19)
        blade=inner&(yy%2==1)
        zones=[('perimeter',~(rim|inner),base,top),
               ('louvre',blade,base,top-.015),
               ('vent recess',inner&~blade,base,top-.035),
               ('side return',rim,base if dx==6 else split,split if dx==6 else top)]
        parts=[]
        for label,mask,low,high in zones:
            pixels=image.copy()
            pixels[~mask]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(pixels)):
                parts.append(box(label,((l-16)/32,(16-b)/32,low),((r-16)/32,(16-t)/32,high),
                                 layer['color'],surface=batch.surface(crop),surfaceAxis='XY'))
        ident='CMU3DHunterGeneratorVent'+('Forward' if forward else 'Rear')+('Left' if dx==6 else 'Right')
        models.append(dict(type='cmu3DModel',id=ident,label='Hunter generator vent',status='draft',
                           sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=sprite['sprite'],
                           referenceState='terminal',referenceDirection=1,sourceDirections=4,sourcePinnedFacing=True,
                           referenceTint=layer['color'],sourceSpriteOffset=sprite['offset'],groundOffset=f'{dx/32},{dy/32}',
                           parts=parts,spriteStates={'terminal':dict(delays=[1],frames=[dict(parts=parts)])},
                           description='Saved north-facing generator vent. Case thickness, the recessed blades and the return in the shared rim are inferred.'))
        batch.credit(sprite['sprite'],art.metadata[sprite['sprite']])
    batch.write(models)


if __name__=='__main__':
    main()
