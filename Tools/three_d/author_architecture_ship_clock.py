"""Cat-clock body and moving tail on the stock wall face."""
from PIL import Image
import numpy as np
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def frame(image,batch):
    y,x=np.indices((32,32))
    pixels=np.array(image)
    parts=[]
    for label,mask,front,rear in [('tail',y>=22,-.534,-.505),('dial',(x>=14)&(x<19)&(y>=15),-.57,-.478),
                                  ('housing',y<32,-.555,-.478)]:
        section=pixels.copy()
        section[~mask]=0
        pixels[mask]=0
        for l,t,r,b,patch in opaque_rects(Image.fromarray(section)):
            parts.append(box(label,((l-16)/32,front,1.80+(16-b)/32),((r-16)/32,rear,1.80+(16-t)/32),
                             '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    return parts


def main():
    src='_RMC14/Objects/Devices/clocks.rsi'
    art=Sources()
    batch=SurfaceBatch('ship_clock','ShipClock','CMU3DShipClockArt')
    states={}
    for state in ('cat_clock_motion','cat_clock_stare','cat_clock_stopped'):
        art.frame(src,state)
        meta=next(v for v in art.metadata[src]['states'] if v['name']==state)
        delays=meta.get('delays',[[1]])[0]
        states[state]=dict(delays=delays,frames=[dict(parts=frame(art.frame(src,state,0,i),batch)) for i in range(len(delays))])
    batch.credit(src,art.metadata[src])
    batch.write([dict(type='cmu3DModel',id='CMU3DShipCatClock',label='Cat clock',status='draft',
        sourcePrototypes=['RMCCatClock'],referencePrototype='RMCCatClock',referenceRsi=src,referenceState='cat_clock_motion',
        sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
        parts=states['cat_clock_motion']['frames'][0]['parts'],spriteStates=states,
        description='Stock clock animation. Housing and dial project .077 and .092 from the wall skin. Inferred 1.80 height. Keep the along-wall offset and swing the tail clear of the backing.')])


if __name__=='__main__':
    main()
