# CMU14
"""Two-cell alley dumpsters with independent base and alternating lid states."""
import argparse
from copy import deepcopy
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources,part
from map_fixture_batch import export_batch,RSI_YAW_OFFSET

ART='CMU14/Structures/dumpsters.rsi'
PREFIX='CMU3DMapAlleyBin'
MODEL=bm.WORLD_SOURCE/'cmu_map_alleybins.yml'
FACES=('South','North','East','West')
COLORS=('blue','red')


def geometry(image,direction,frame):
    l,t,r,b=image.getbbox()
    cut=b-(19,21,17,17)[direction]
    # Project world y + z/2 into the oblique source. The sheet offset and
    # handedness place the hinges on the appropriate end of the fixture.
    front=(80-b)/32
    x=lambda n:(n-48)/32
    depth=1 if direction<2 else 2
    height=(b-cut)/16
    if direction==1:
        depth=.75
    elif direction==0:
        depth=.9375
    # Recessed tub and rear return beneath the two cover leaves.
    for label,a,c,d,e,z0,z1 in (
            ('Bottom',l+4,r-4,.07,depth-.09,.145,.201),
            ('Rear',l+4,r-4,depth-.14,depth-.09,.201,height-.26),
            ('Left',l+4,l+6,.07,depth-.14,.201,height-.26),
            ('Right',r-6,r-4,.07,depth-.14,.201,height-.26)):
        yield part(label,[x(a),front+d,z0],[x(c),front+e,z1],'#252330')
    # Inside rim ties the lid hinges and front skin into the side walls.
    for a,c in ((l+4,l+6),(r-6,r-4)):
        yield part('Side return',[x(a),front+.012,.201],[x(c),front+.07,height-.025],'#252330')
        yield part('Hinge ledge',[x(a),front+.07,height-.26],
                   [x(c),front+depth-.16,height-.025],'#252330')
    for a,y,c,v,color in runs(image.crop((l,cut,r,b)),l,cut):
        reach=.012 if v<b else .122
        yield part(f'Front {a}.{y}',[x(a),front,-.01 if v==b else (b-v)/16],
                   [x(c),front+reach,(b-y)/16-(.025 if y==cut else 0)],'#'+bytes(color).hex().upper())
    # A raised leaf uses depth strips when viewed along the hinge,
    # width strips when viewed from the end. Offset by half the rise so
    # the projected artwork stays on its original pixel centers.
    opened=frame in (0,2)
    def lid(x0,x1,top,bottom,rise,previous=None):
        if top>=bottom:
            return
        for a,y,c,v,color in runs(image.crop((x0,top,x1,bottom)),x0,top):
            near=(cut-v)/32-rise/2
            rear=(cut-y)/32-rise/2
            if previous is not None and abs(rise-previous)<.025 and y==top:
                rear+=(rise-previous)/2
            high=height+rise
            yield part(f'Lid {a}.{y}',[x(a),front+near,high-.025],
                       [x(c),front+rear,high],'#'+bytes(color).hex().upper())

    if direction<2:
        for half,start in enumerate((l,l+32)):
            if not opened or half!=(direction ^ (frame//2)):
                yield from lid(start,start+32,t,cut,0)
                continue
            previous=None
            for y in range(t,cut):
                if direction==0:
                    # The opening below the leaf exposes the inner rim.
                    rise=min(.4,(y-t)*.017) if y<cut-8 else 0
                else:
                    rise=(cut-y-1)/62
                yield from lid(start,start+32,y,y+1,rise,previous)
                previous=rise
    elif opened:
        split=cut-32
        upper=(frame==2)==(direction==2)
        yield from lid(l,r,split if upper else t,cut if upper else split,0)
        for a in range(l,r):
            step=a-l if direction==2 else r-1-a
            rise=step/124
            # Stop the raised cover at the rim, leaving the front and
            # central edges in place rather than sliding through the wall.
            end=split if upper else cut
            start=t if upper else split
            transition=min(end-start,int(rise/.023)+1)
            yield from lid(a,a+1,start,end-transition,rise)
            previous=rise
            for y in range(end-transition,end):
                current=min(rise,(end-1-y)*.023)
                yield from lid(a,a+1,y,y+1,current,previous)
                previous=current
    else:
        yield from lid(l,r,t,cut,0)


def models():
    source=Sources()
    for color in COLORS:
        owner='AU14Dumpster'+color.title()
        source.frame(ART,color)
        timings={m['name']:m.get('delays',[[1]]*4) for m in source.metadata[ART]['states']}
        poses=[]
        for i in range(4):
            base=source.frame(ART,color,i)
            states={}
            for state in (color,color+'-open'):
                delays=timings[state][i]
                frames=[]
                for j in range(len(delays)):
                    image=base.copy()
                    if state!=color:
                        image.alpha_composite(source.frame(ART,state,i,j))
                    frames.append(list(geometry(image,i,j if state!=color else None)))
                states[state]=(frames,delays)
            poses.append(states)
        count=max((len(p)+127)//128 for states in poses for frames,_ in states.values() for p in frames)
        for section in range(count):
            ids=[PREFIX+color.title()+face+str(section) for face in FACES]
            for i,uid in enumerate(ids):
                variants={}
                for state,(frames,delays) in poses[i].items():
                    split=[dict(parts=p[len(p)*section//count:len(p)*(section+1)//count]) for p in frames]
                    variants[state]=dict(frames=split,delays=list(delays))
                yield dict(type='cmu3DModel',id=uid,label='Dumpster '+uid[len(PREFIX):],status='draft',
                           sourcePrototypes=[owner] if not section and not i else [],referencePrototype=owner,
                           referenceRsi=ART,referenceState=color,referenceDirection=i,sourceDirections=4,
                           sourceSpriteOffset='0.5,0.5',directionalModels=ids,yawOffset=RSI_YAW_OFFSET[i],
                           parts=deepcopy(variants[color]['frames'][0]['parts']),spriteStates=variants,
                           description='See SOURCES_MAP_ALLEYBINS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_alleybins.py',list(models()),parser.parse_args().check)
