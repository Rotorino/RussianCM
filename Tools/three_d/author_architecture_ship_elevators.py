"""Five-tile requisitions platform. All source clocks and pivots remain stock."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_ship_hulls import box

SRC='_RMC14/Effects/elevator.rsi'
NAME='CMU3DShipCargoElevator'
LOW='supply_elevator_lowered'
HIGH='supply_elevator_raised'
UP='supply_elevator_raising'
DOWN='supply_elevator_lowering'


def height(state,i):
    if state==HIGH:
        return 0
    if state==LOW:
        return -.92
    progress=(i+1 if state==UP else 21-i)/21
    return -.92*(1-progress)


def shape(batch,image,z):
    result=[]
    def panel(name,l,t,r,b,low,high):
        patch=image.crop((l,t,r,b))
        assert patch.getchannel('A').getextrema()==(255,255)
        result.append(box(name,((l-80)/32,(80-b)/32,low),((r-80)/32,(80-t)/32,high),
                          '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XY'))
    panel('North lip',0,0,160,4,-1.12,0)
    panel('South lip',0,156,160,160,-1.12,0)
    panel('West guide',0,4,4,156,-1.12,0)
    panel('East guide',156,4,160,156,-1.12,0)
    panel('Platform',4,4,156,156,z-.15,z)
    result.append(box('Well base',(-2.375,-2.375,-1.12),(2.375,2.375,-1.07),'#232323'))
    return result


def main():
    batch=StagedBatch('ship_elevators','ShipElevators','CMU3DShipElevatorArt')
    art=Sources()
    art.frame(SRC,LOW)
    meta=art.metadata[SRC]
    batch.credit(SRC,meta)
    states={}
    for state in (LOW,UP,HIGH,DOWN):
        timing=next(e for e in meta['states'] if e['name']==state).get('delays',[[1]])[0]
        frames=[]
        for i,delay in enumerate(timing):
            image=art.frame(SRC,state,0,i)
            assert image.size==(160,160)
            frames.append(dict(parts=shape(batch,image,height(state,i))))
        states[state]=dict(delays=timing,frames=frames)
    batch.write([dict(type='cmu3DModel',id=NAME,label='Requisitions cargo elevator',status='draft',
        referencePrototype='CMCargoElevator',sourcePrototypes=['CMCargoElevator'],sourceDirections=1,
        referenceRsi=SRC,referenceState=LOW,sourceSpriteOffset='0,0',sourceSpriteRotates=True,
        useEntityRotation=True,placement='floor',spriteStates=states,parts=states[LOW]['frames'][0]['parts'],
        description='Five-tile painted footprint. Inferred .125 tile guides and .15 thick deck traveling .92 tile within the story. Stock 21-frame motion in each direction. Only the visible floor slab opens.') ])


if __name__=='__main__':
    main()
