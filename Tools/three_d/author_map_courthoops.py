# CMU14 - saved fixture artwork and contact validation.
"""Outdoor and indoor basketball hoops, preserving all four court elevations."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL=bm.WORLD_SOURCE/'cmu_map_courthoops.yml'
ART='_RMC14/Structures/basketball_hoop.rsi'
OWNER='RMCBasketballHoop'
FACES=('South','North','East','West')
IDS=['CMU3DMapCourtHoop'+d for d in FACES]


def geometry(source,direction):
    image=source.frame(ART,'hoop',direction)
    for x,y,r,b,c in runs(image):
        red=c[0]>c[1]+40
        if direction<2:
            if c[3]<255:
                label,front,rear='Net cord',(-.256 if y>=16 else -.167),(-.242 if y>=16 else -.147)
            elif direction==0 and red and y>=11:
                # The back of the rim meets the board and the front edge projects
                # toward the court. The two side rails leave the center open.
                label='Rim'
                front,rear={11:(-.081,-.03),12:(-.148,-.068),13:(-.195,-.14),
                            14:(-.25,-.185),15:(-.277,-.238)}[y]
            elif b<=13:
                label,front,rear='Backboard',-.03,.03
                if direction==1 and x>=11 and r<=21 and y>=3:
                    label,front='Mount',-.083
            else:
                label,front,rear='Post',-.051,.051
        else:
            l,h=(x,r) if direction==2 else (32-r,32-x)
            if c[3]<255:
                label,front,rear='Net cord',-.109,-.101
            elif red:
                label='Rim'
                if l<=7 or h>=14 and y in (10,11):
                    front,rear=-.113,.113
                elif y==9:
                    front,rear=.089,.121
                else:
                    front,rear=-.121,-.089
            elif h<=5:
                label,front,rear='Post',-.06,.06
            elif l>=6:
                label,front,rear='Backboard',-.25,.25
            else:
                label,front,rear='Mount',-.084,.084
        alpha=c[3]!=255
        color=('#%02X%02X%02X%02X'%c if alpha else '#%02X%02X%02X'%c[:3])
        yield part(f'{label} {x}.{y}',[(x-16)/32,front,(32-b)/32],
                   [(r-16)/32,rear,(32-y)/32],color,**({'singleSided':True} if alpha else {}))


    if direction==1:
        # The stock rear elevation hides the rim. Its far face still needs
        # an open basket and target lines when approached from the court.
        red='#AE4222'
        for side in (-1,1):
            x=side*.14
            yield part(f'Target side {side}',[x-.014,.03,.67],[x+.014,.034,.88],red)
            x=side*.106
            yield part(f'Rim rail {side}',[x-.014,.061,.642],[x+.014,.246,.679],red)
            yield part(f'Rim joint {side}',[x-.025,.03,.642],[x+.025,.08,.679],red)
            yield part(f'Rim corner {side}',[x-.025,.235,.642],[x+.025,.26,.679],red)
            x=side*.052
            for end,depth in enumerate((.055,.234)):
                yield part(f'Net cord {side}.{end}',[x-.008,depth,.46],[x+.008,depth+.012,.645],
                           '#E3DED8BF',singleSided=True)
        yield part('Target top',[-.154,.03,.88],[.154,.034,.906],red)
        yield part('Rim bracket',[-.094,.03,.642],[.094,.064,.679],red)
        yield part('Rim front',[-.085,.232,.642],[.085,.263,.679],red)
        for depth in (.058,.234):
            yield part(f'Net bottom {depth}',[-.059,depth,.459],[.059,depth+.01,.466],
                       '#E3DED8BF',singleSided=True)
    if direction==0:
        # Continue the upright behind the foreground rim. Thin net threads
        # connect the spaced knots along the two outside edges.
        yield part('Post behind rim',[-2/32,-.051,16/32],[2/32,.051,17/32],'#343336')
        for side in (-1,1):
            x=side*2/32
            yield part(f'Net edge {side}',[x-.002,-.255,13/32],[x+.002,-.243,16/32],
                       '#E3DED8BF',singleSided=True)


def author(check):
    source=Sources()
    entries=[]
    for i,uid in enumerate(IDS):
        parts=list(geometry(source,i))
        # Side elevations use a local front axis so the standard rear-contact
        # solver can measure the actual textured center post of the court rail.
        if i>=2:
            for piece in parts:
                x,y,z=piece['min']
                X,Y,Z=piece['max']
                if i==2:
                    piece.update(min=[y,-X,z],max=[Y,-x,Z])
                else:
                    piece.update(min=[-Y,x,z],max=[-y,X,Z])
        entries.append(dict(type='cmu3DModel',id=uid,label='Basketball hoop '+FACES[i],status='draft',
            sourcePrototypes=[OWNER] if i==0 else [],referencePrototype=OWNER,referenceRsi=ART,
            referenceState='hoop',sourceDirections=4,referenceDirection=i,directionalModels=list(IDS),
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[i] if i<2 else 0,
            backWallMountTargets=['RMCBarricadeWireRail'] if i>=2 else [],
            parts=parts,spriteStates={'hoop':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description='See SOURCES_MAP_COURTHOOPS.md for the directional art, rim and transparent net.'))
    export_batch(MODEL,'author_map_courthoops.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
