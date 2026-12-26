"""Stemless basin and drain-buffer surface using all four original facings."""
import numpy as np
from PIL import Image
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

IDS=['CMU3DShipBasin'+s for s in ('South','North','East','West')]
SRC='Structures/Furniture/sink.rsi'
REF='SinkStemless'


def pose(art,batch,d,filled):
    image=art.frame(SRC,'sink-fill-1' if filled else 'sink',d)
    pixels=np.array(image)
    y,x=np.indices((32,32))
    well=np.asarray(art.frame(SRC,'sink-fill-1',d))[:,:,3]>0
    tap=[(x==15)&(y<=3),(x==15)&(y>=28),(x<=3)&(y==7),(x>=28)&(y==7)][d]
    parts=[]
    regions=[('Water',well,.949,.952)] if filled else [
        ('Basin',well,.852,.949),('Tap',tap,.852,1.056),('Rim',y<32,.852,.985)]
    for label,mask,lo,hi in regions:
        section=pixels.copy()
        section[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(section)):
            parts.append(box(label,((l-16)/32,(16-b)/32,lo),((r-16)/32,(16-t)/32,hi),
                '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    if not filled and d in (0,1):
        # Both saved wall panels recede .022 from the tile boundary at basin height.
        near,far=(.5,.522) if d==0 else (-.522,-.5)
        for left in (-.125,.0625):
            parts.append(box('Back plate',(left,near,.867),(left+.046875,far,.956),'#53555B'))
    assert not np.any(pixels[:,:,3])
    return dict(parts=parts)


def main():
    batch=StagedBatch('ship_sinks','ShipBasins','CMU3DShipBasinArt')
    art=Sources()
    models=[]
    for d,name in enumerate(IDS):
        states={state:dict(delays=[1],frames=[pose(art,batch,d,state!='sink')]) for state in ('sink','sink-fill-1')}
        models.append(dict(type='cmu3DModel',id=name,label=name[9:],status='draft',
            sourcePrototypes=[REF] if d==0 else [],referencePrototype=REF,referenceRsi=SRC,
            referenceDirection=d,directionalModels=IDS,referenceState='sink',sourceDirections=4,
            sourceSpriteRotates=True,useEntityRotation=True,yawOffset=[0,-180,-90,90][d],
            sourceSpriteOffset='0,0',parts=states['sink']['frames'][0]['parts'],spriteStates=states,
            placement='floor',description='Wall basin at inferred .985 rim height and .133 depth below rim. Inferred .022 rear plates bridge the recess at both saved wall types. Fill follows drain buffer, not supply.'))
    batch.credit(SRC,art.metadata[SRC])
    batch.write(models)


if __name__=='__main__':
    main()
