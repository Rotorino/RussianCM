"""Chemistry counter case set behind the saved shutter envelope."""
import numpy as np
from PIL import Image
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

ID='CMU3DShipSmartFridge'
SRC='Structures/Machines/smartfridge.rsi'
REF='SmartFridge'


def powered(art):
    opened=art.frame(SRC,'smartfridge_open')
    door=art.frame(SRC,'smartfridge_door')
    # Both layers currently follow the same power flag. Door fully covers the light.
    assert not np.any((np.asarray(opened)[:,:,3]>0)&(np.asarray(door)[:,:,3]!=255))
    return Image.alpha_composite(Image.alpha_composite(art.frame(SRC,'smartfridge'),opened),door)


def frame(art,batch,state):
    image=powered(art) if state=='smartfridge' else art.frame(SRC,state)
    parts=[]
    def panel(label,l,t,r,b,near,far=.47):
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(label,((l+x-16)*.028,near,(32-t-y1)/23),
                ((l+x1-16)*.028,far,(32-t-y)/23),'#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    if state=='panel':
        panel('Cover',0,0,32,32,.151,.153)
    else:
        panel('Hood',0,0,32,8,.165)
        panel('Fascia',0,8,32,10,.158)
        panel('Left rail',0,10,4,27,.166)
        panel('Upper rail',4,10,17,11,.166)
        panel('Cooler door',4,11,17,27,.185)
        panel('Divider',17,10,19,27,.166)
        panel('Screen',19,10,31,20,.177)
        panel('Output',19,20,31,27,.162)
        panel('End rail',31,10,32,27,.166)
        panel('Plinth',0,27,32,32,.155)
    return dict(parts=parts)


def main():
    art=Sources()
    batch=StagedBatch('ship_fridge','ShipSmartFridge','CMU3DShipSmartArt')
    states={s:dict(delays=[1],frames=[frame(art,batch,s)]) for s in ('off','smartfridge','panel')}
    batch.credit(SRC,art.metadata[SRC])
    batch.write([dict(type='cmu3DModel',id=ID,label='Chemistry smart fridge',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='off',
        sourceDirections=1,sourceSpriteRotates=True,useEntityRotation=False,sourceSpriteOffset='0,0',
        parts=states['off']['frames'][0]['parts'],spriteStates=states,placement='floor',
        description='Inferred .319 deep counter cabinet from .151 to .47 inside the chemistry counter, behind the moving shutter. Power drives all three stock display layers together.') ])


if __name__=='__main__':
    main()
