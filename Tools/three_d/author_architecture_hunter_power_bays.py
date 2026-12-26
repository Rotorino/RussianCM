"""Model the two exposed main-deck SMES cabinets and original cable terminal fittings."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_beds import panels
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    power=json.loads((GENERATED/'architecture-hunter-power-cabinets.json').read_bytes())
    inventory=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    catalog={v['id']:v for v in inventory['prototypes']}
    terminals=json.loads((GENERATED/'architecture-hunter-power-sources.json').read_bytes())['cables']
    batch=SurfaceBatch('hunter_power_bays','HunterPowerBays','CMU3DHunterPowerBayArt')
    art=Sources()
    models=[]
    y,x=np.indices((32,32))
    for ref,spec in power['families'].items():
        if 'Offset' not in ref:
            continue
        sprite=spec['sprite']
        src=sprite['sprite']
        image=np.asarray(art.frame(src,'smes'))
        # Feet are outboard of the supply connector; the inlet passes through the
        # recessed middle of the lower front lip.
        parts=[]
        frame=(x<6)|(x>=26)|(y<3)
        readout=(x>=14)&(x<24)&(y>=4)&(y<11)
        columns=((x>=6)&(x<12)|(x>=13)&(x<19)|(x>=20)&(x<26))&(y>=14)&(y<29)
        foot=((x>=3)&(x<6)|(x>=26)&(x<29))&(y>=29)
        plate=~(frame|foot|columns|readout)
        for label,mask,front,rear in [('outer case',frame&~foot,-.175,.225),
                                      ('floor bearings',foot,-.175,.225),
                                      ('top readout',readout,-.17,-.08),
                                      ('cell faces',columns,-.182,-.08),
                                      ('front plate',plate&(y<29),-.19,-.08),
                                      ('lower inlet lip',plate&(y>=29),-.19,-.08)]:
            pixels=image.copy()
            pixels[~mask]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(pixels)):
                # The closed skirt sits above the cable head, with floor contact
                # retained on the two sides. The stock front painting covers it.
                def z(row):
                    bottom=0 if label=='floor bearings' or label=='outer case' else .057
                    return (32-row)/20+bottom*max(0,(row-29)/3)
                parts.append(box(label,((l-16)/32,front,z(b)),((r-16)/32,rear,z(t)),'#302828'))
                parts.append(box(label+' paint',((l-16)/32,front-.001,z(b)),((r-16)/32,front,z(t)),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
        parts.append(box('rear cover',(-10/32,.20,.065),(10/32,.225,1.45),'#393030'))
        models.append(dict(type='cmu3DModel',id='CMU3DHunterMainPowerCabinet'+ref.split('SouthOffset')[1],
                           label='Hunter power storage cabinet',status='draft',sourcePrototypes=[ref],referencePrototype=ref,
                           referenceRsi=src,referenceState='smes',referenceDirection=0,sourceDirections=1,sourcePinnedFacing=True,
                           sourceSpriteOffset=sprite['offset'],groundOffset=','.join(str(round(float(v)*32)/32) for v in sprite['offset'].split(',')),
                           parts=parts,spriteStates={'smes':dict(delays=[1],frames=[dict(parts=parts)])},
                           description='Saved stationary power case with a recessed bottom inlet. Height, cabinet depth, internal cell relief and terminal clearance are inferred.'))
        batch.credit(src,art.metadata[src])
    for ref in sorted({r['prototype'] for r in terminals}):
        sprite=catalog[ref]['sprite']
        src=sprite['sprite']
        direction=0 if sprite['overrideDir']=='South' else 1
        img=art.frame(src,'term',direction)
        wire=y>=22 if direction==0 else y<10
        middle=(x>=12)&(x<20)&(y>=12)&(y<20)
        parts=[]
        for mask,high,label in [(wire,.018,'floor cable'),(middle,.044,'socket insert'),(~(wire|middle),.052,'socket case')]:
            parts+=panels(img,mask,0,high,label,batch,'#FFFFFF',sides='#403936')
        models.append(dict(type='cmu3DModel',id='CMU3DHunterCable'+ref.split('Term')[-1],label='Hunter cable terminal',status='draft',
                           sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState='term',
                           sourceDirections=4,referenceDirection=direction,sourcePinnedFacing=True,sourceSpriteOffset=sprite['offset'],
                           groundOffset=','.join(str(round(float(v)*32)/32) for v in sprite['offset'].split(',')),
                           parts=parts,spriteStates={'term':dict(delays=[1],frames=[dict(parts=parts)])},
                           description='Source floor cable, plug head and recessed socket. Wire thickness and socket depth are inferred.'))
        batch.credit(src,art.metadata[src])
    assert len(models)==6 and len({m['id'] for m in models})==6
    batch.write(models)


if __name__=='__main__':
    main()
