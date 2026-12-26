"""Hunter hydroponics trays in their saved unplanted state."""
import json
import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    rows=json.loads((GENERATED/'architecture-hunter-trays.json').read_bytes())['placements']
    ref,={r['prototype'] for r in rows}
    src,={r['sprite'] for r in rows}
    cat=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprite=next(p['sprite'] for p in cat['prototypes'] if p['id']==ref)
    base,*alerts=sprite['layers']
    assert sprite['overrideDir']=='South' and base=={'state':'yautja_tray'}
    assert len(alerts)==5 and all(not v['visible'] for v in alerts)
    art=Sources()
    state=base['state']
    im=art.frame(src,state)
    assert im.getbbox()==(0,17,32,31)
    batch=SurfaceBatch('hunter_trays','HunterTrays','CMU3DHunterTrayArt')
    parts=[]
    pixels=np.array(im)
    y,x=np.indices((32,32))
    # Eight projected rows show the growing surface, the remaining six the case.
    for label,mask,height in [('case',y>=25,.72),('lip',(x<3)|(x>=29)|(y==17)|(y==24),.78),
                              ('inner return',(y==18)|(y==23),.745),('bed',y<32,.725)]:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            if label=='case':
                lo=((l-16)/32,-.375,(31-b)*.12)
                hi=((r-16)/32,.375,(31-t)*.12)
            else:
                lo=((l-16)/32,(21-b)*.09375,.72)
                hi=((r-16)/32,(21-t)*.09375,height)
            parts.append(box(label,lo,hi,'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ' if label=='case' else 'XY'))
    model=dict(type='cmu3DModel',id='CMU3DHunterGrowingTray',label='Hunter hydroponics tray',status='draft',
               sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,
               sourceDirections=1,referenceDirection=0,sourcePinnedFacing=True,sourceSpriteOffset='0,0',
               parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
               description='Stock empty tray. Depth .75, housing height .72 and raised lip .78 inferred from the painted projection. Additional visible crop and alert layers require fallback.')
    batch.credit(src,art.metadata[src])
    batch.write([model])


if __name__=='__main__':
    main()
