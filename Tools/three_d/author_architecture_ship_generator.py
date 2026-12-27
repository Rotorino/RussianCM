"""Portable generator with independent three-frame body and indicator clocks."""
import numpy as np
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

ID='CMU3DShipPortableGenerator'
REF='PortableGeneratorJrPacman'
SRC='Structures/Power/Generation/portable_generator.rsi'
RUN='portgen3on'
LIGHT='portgen3on_unlit'


def frame(art,batch,state,i):
    case=art.frame(SRC,RUN if state==LIGHT else state,0,i)
    parts=[]
    def panel(label,l,t,r,b,near,far=.30):
        for x,y,x1,y1,crop in opaque_rects(case.crop((l,t,r,b))):
            parts.append(box(label,((l+x-16)/38,near,(28-t-y1)/28),((l+x1-16)/38,far,(28-t-y)/28),
                '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    for label,l,t,r,b,depth in [('Left rail',4,8,7,22,.295),('Top',7,8,22,16,.248),
            ('Right rail',22,8,27,22,.295),('Engine',7,16,16,18,.28),('Panel',16,16,19,18,.288),
            ('Vents',19,16,22,18,.269),('Chassis',7,18,22,22,.295),
            ('Foot',4,22,13,28,.19),('Lower unit',13,22,27,28,.272)]:
        panel(label,l,t,r,b,-depth)
    if state==LIGHT:
        light=art.frame(SRC,LIGHT,0,i)
        if light.getbbox():
            assert light.getbbox()==(16,16,19,18)
            assert np.array_equal(np.asarray(case)[16:18,16:19],np.asarray(art.frame(SRC,RUN))[16:18,16:19])
            # Keep the native lamp alpha, including its two translucent rows.
            part=box('Lamp',(0,-.29,10/28),(3/38,-.289,12/28),'#FFFFFF',
                     surface=batch.surface(light.crop(light.getbbox())),surfaceAxis='XZ')
            part['unshaded']=True
            parts.append(part)
    return dict(parts=parts)


def main():
    art=Sources()
    batch=SurfaceBatch('ship_generator','ShipPortableGenerator','CMU3DShipGenArt')
    art.frame(SRC,'portgen3')
    batch.credit(SRC,art.metadata[SRC])
    states={}
    for state in ('portgen3',RUN,LIGHT):
        delays=next(s for s in art.metadata[SRC]['states'] if s['name']==state).get('delays',[[1]])[0]
        states[state]=dict(delays=delays,frames=[frame(art,batch,state,i) for i in range(len(delays))])
    batch.write([dict(type='cmu3DModel',id=ID,label='Portable generator',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='portgen3',
        sourceDirections=1,sourceSpriteOffset='0,0',parts=states['portgen3']['frames'][0]['parts'],
        spriteStates=states,placement='floor',
        description='Fixture depth .6 with inferred .714 height. Stock three-frame motor and lamp clocks sampled separately by the live client.') ])


if __name__=='__main__':
    main()
