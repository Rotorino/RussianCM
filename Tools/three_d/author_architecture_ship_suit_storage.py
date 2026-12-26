"""Deck-bolted Bush suit storage with the stock one-piece door states."""
from PIL import Image
import numpy as np

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from architecture_colmartech_inventory import survey

RSI='CMU14/Structures/Storage/suit_storage_cm13.rsi'
REF='CMUSuitStorageUnitCompressionUSCM'


def parts(image,batch,opened):
    pixels=np.array(image)
    y,x=np.indices((32,32))
    regions=[('open door',x>=26,-.48,-.35),('recess',(x>=12)&(x<25)&(y>=8)&(y<30),.18,.375)] if opened else [
        ('door',(x>=12)&(x<25)&(y>=8)&(y<30),-.39,.375)]
    regions.extend([('header',y<8,-.37,.375),('controls',x<12,-.375,.375),('frame',y<32,-.35,.375)])
    result=[]
    for label,mask,front,rear in regions:
        section=pixels.copy()
        section[~mask]=0
        pixels[mask]=0
        for l,t,r,b,patch in opaque_rects(Image.fromarray(section)):
            result.append(box(label,((l-16)/32,front,(32-b)/16),((r-16)/32,rear,(32-t)/16),
                              '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    return result


def main():
    survey('.rsi',16,'architecture-ship-suit-storage.json',{REF})
    art=Sources()
    closed=art.frame(RSI,'closed')
    opened=art.frame(RSI,'open')
    assert all(not art.frame(RSI,key).getbbox() for key in ('locked','unlocked'))
    welded=Image.alpha_composite(closed,art.frame(RSI,'welded'))
    batch=SurfaceBatch('ship_suit_storage','ShipSuitStorage','CMU3DShipSuitStorageArt')
    states={key:dict(frames=[dict(parts=parts(frame,batch,key=='open'))],delays=[1])
            for key,frame in [('closed',closed),('open',opened),('welded',welded)]}
    batch.credit(RSI,art.metadata[RSI])
    batch.write([dict(type='cmu3DModel',id='CMU3DShipSuitStorage',label='Compression suit locker',status='draft',
                      referencePrototype=REF,sourcePrototypes=[REF],referenceRsi=RSI,referenceState='closed',
                      sourceDirections=1,sourceSpriteOffset='0,0',parts=states['closed']['frames'][0]['parts'],
                      spriteStates=states,description='Stock open and shut prints. Both lock states are transparent. Two-tile height, door projection, recess and .75 case depth inferred. Contents remain in storage.')])


if __name__=='__main__':
    main()
