"""Almayer's liquid oxygen cylinder uses the SS14 art, including its lock lamp."""
from math import sqrt
from PIL import Image
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Structures/Storage/canister.rsi'
REF='LiquidOxygenCanister'
ID='CMU3DMapGasCanisterLiquidOxygen'
STATES=('blue','unlocked','locked','can-o0','can-o1','can-o2','can-o3','can-open','can-connector')


def main():
    batch=SurfaceBatch('ship_canister','ShipCryoCanister','CMU3DShipCryoInk')
    art=Sources()
    base=art.frame(SRC,'blue')
    batch.credit(SRC,art.metadata[SRC])
    def ink(state,i=0):
        image=art.frame(SRC,state,0,i)
        if state=='can-open':
            composite=Image.alpha_composite(base,image)
            composite.putalpha(image.getchannel('A').point(lambda a: 255 if a else 0))
            image=composite
        result=[]
        for left in range(7,29,2):
            depth=sqrt(max(9,81-(left-15)**2))/36
            for x,t,r,b,crop in opaque_rects(image.crop((left,0,left+2,32))):
                near,far=-depth,depth
                if state!='blue':
                    near-=.008 if state in ('can-open','can-connector') else .012
                    far=near+.004
                part=box(state,((left+x-16)/36,near,(30-b)/29),((left+r-16)/36,far,(30-t)/29),
                         '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ')
                if state in ('locked','unlocked') or state.startswith('can-o') and state!='can-open':
                    part['unshaded']=True
                result.append(part)
        return result
    shell=ink('blue')
    states={}
    for state in STATES:
        delays=next(e for e in art.metadata[SRC]['states'] if e['name']==state).get('delays',[[1]])[0]
        layers=shell+ink('unlocked') if state in STATES[3:7] else shell
        states[state]=dict(delays=delays,frames=[dict(parts=layers+([] if state=='blue' else ink(state,i)))
                                                for i in range(len(delays))])
    batch.write([dict(type='cmu3DModel',id=ID,label='Liquid oxygen canister',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='blue',
        sourceDirections=1,sourceSpriteOffset='0,0',placement='floor',parts=shell,spriteStates=states,
        description='Round .5 tile shell inside the .5 square stock fixture. One tile height and valve recesses inferred. Pressure previews include the default unlocked indicator.') ])


if __name__=='__main__':
    main()
