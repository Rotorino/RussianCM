"""The saved Bush console owns the belt and handles created by OnTreadmillMapInit."""
import numpy as np
from PIL import Image

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

RSI='CMU14/Structures/Gym/treadmill.rsi'
REF='CMUTreadmill'


def layers(art,running,index):
    suffix='on' if running else 'off'
    front=art.frame(RSI,'console_'+suffix,2,index)
    rear=art.frame(RSI,'back_'+suffix,2,index)
    handles=art.frame(RSI,'treadmill_overlay')
    return rear,front,handles


def parts(images,batch):
    result=[]
    for i,image in enumerate(images):
        pixels=np.array(image)
        y,x=np.indices((32,32))
        zones=[('belt',y>=16,-.388,.388),('console',x>=24,-.216,.216),
               ('side rail',y>=0,-.315,.315)] if i!=2 else [('handles',y>=0,-.415,-.315)]
        for name,mask,near,far in zones:
            section=pixels.copy()
            section[~mask]=0
            pixels[mask]=0
            for l,t,r,b,patch in opaque_rects(Image.fromarray(section)):
                z=lambda row:(32-row)/96 if row>=16 else 1/6+(16-row)/15
                shift=-1 if i==0 else 0
                result.append(box(name,(shift+(l-16)/32,near,z(b)),(shift+(r-16)/32,far,z(t)),
                                  '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    return result


def main():
    batch=SurfaceBatch('ship_treadmill','ShipTreadmill','CMU3DShipTreadmillArt')
    art=Sources()
    art.frame(RSI,'console_off',2)
    meta={row['name']:row for row in art.metadata[RSI]['states']}
    states={}
    for suffix in ('off','on'):
        key='console_'+suffix
        delays=meta[key].get('delays',[[1]]*4)[2]
        assert delays==meta['back_'+suffix].get('delays',[[1]]*4)[2]
        states[key]=dict(delays=delays,frames=[
            dict(parts=parts(layers(art,suffix=='on',i),batch)) for i in range(len(delays))])
    batch.credit(RSI,art.metadata[RSI])
    name='CMU3DShipTreadmillEast'
    batch.write([dict(type='cmu3DModel',id=name,label='Bush treadmill',status='draft',
        referencePrototype=REF,sourcePrototypes=[REF],referenceRsi=RSI,referenceState='console_off',
        sourceDirections=4,referenceDirection=2,directionalModels=['','',name,''],useEntityRotation=True,
        yawOffset=-90,sourceSpriteRotates=True,sourceSpriteOffset='0,0',parts=states['console_off']['frames'][0]['parts'],
        spriteStates=states,description='Saved east console with its map-init rear half one cell west and overlay handles. The source advances both belt halves together. Belt depth, display and rail heights are inferred.')])


if __name__=='__main__':
    main()
