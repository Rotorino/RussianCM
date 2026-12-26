"""Four independently controlled microwave layers from the powered stock machine."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from author_colony_platforms import opaque_rects

ID='CMU3DShipMicrowave'
SRC='Structures/Machines/microwave.rsi'
REF='KitchenMicrowave'
MASKS={'mw_unlit':1,'mw_running_unlit':1,'mwbloody0':2,'mwbloody1':3}


def frame(art,batch,state):
    image=art.frame(SRC,state)
    parts=[]
    def z(y):
        return (27-y)/40 if y<=24 or state!='mwb' else (28-y)*.075/4
    def panel(name,l,t,r,b,near,far):
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            p=box(name,((l+x-16)/40,near,z(t+y1)),((l+x1-16)/40,far,z(t+y)),
                  '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ')
            if state in MASKS and MASKS[state]!=2:
                p['unshaded']=True
            parts.append(p)
    if state in MASKS:
        depth=-.16-.002*MASKS[state]
        panel(state,0,0,32,32,depth,depth+.001)
    else:
        panel('Vent',3,5,29,10,-.124,.16)
        panel('Brow',3,10,29,13,-.155,.16)
        panel('Surround',3,13,7,24,-.16,.16)
        panel('Door',7,13,21,24,-.156,.16)
        panel('Handle',21,13,23,24,-.16,.16)
        panel('Controls',23,13,29,24,-.155,.16)
        panel('Base',3,24,29,28,-.155,.16)
    return dict(parts=parts)


def main():
    batch=StagedBatch('ship_microwaves','ShipMicrowave','CMU3DShipMicrowaveArt')
    art=Sources()
    states={s:dict(delays=[1],frames=[frame(art,batch,s)]) for s in ('mw0','mw','mwb',*MASKS)}
    batch.credit(SRC,art.metadata[SRC])
    batch.write([dict(type='cmu3DModel',id=ID,label='Counter microwave',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='mw0',
        sourceDirections=1,sourceSpriteRotates=True,useEntityRotation=False,sourceSpriteOffset='0,0.2',
        parts=states['mw0']['frames'][0]['parts'],spriteStates=states,placement='surface',
        description='Fixture depth .32. Inferred .625 width and .55 height. Stock .2 screen offset represents worktop elevation. Four ordered layers retain status, power and door paint.') ])


if __name__=='__main__':
    main()
