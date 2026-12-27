"""Salvage chute with a hollow mouth and recessed front grille."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_scrapchutes.yml'
ART='_RMC14/Structures/Piping/disposal.rsi'
OWNER='AUTrashChute'
UID='CMU3DMapScrapChute'
STATE='disposal'


def geometry(image):
    # The mouth spans rows 6..10 in the oblique projection.
    # The inner back wall carries the deep shadow to the bottom of the opening.
    for label,box in [('Back',(6,4,27,6)),('Left',(6,6,11,11)),('Right',(22,6,27,11)),
                      ('Mouth',(11,6,22,11)),('Lip',(6,11,27,16)),('Rim',(6,16,27,17)),('Apron',(6,17,27,29))]:
        x,y,r,b=box
        for u,v,a,z,c in runs(image.crop(box),x,y):
            assert c[3]==255
            if label=='Mouth':
                lo,hi=-2/32,0
                bottom,top=(18-z)/16,(18-v)/16-1/64
            elif label=='Apron':
                lo,hi=-13/32,-12/32
                bottom,top=(29-z)/16 if z<29 else -.01,min((29-v)/16,.75-1/64)
            else:
                lo,hi=(4-z)/32,(4-v)/32
                bottom,top=-.01,.75
                if label=='Rim':
                    bottom=.75-1/64
                if label=='Back':
                    bottom=.75-1/64
            if hi>lo:
                yield part(f'{label} {u}.{v}',[(u-16)/32,lo,bottom],[(a-16)/32,hi,top],
                           '#%02X%02X%02X'%c[:3])
    yield part('Base',[-5/32,-7/32,-.01],[6/32,0,7/16],'#0E191E')
    yield part('Left post',[-10/32,-2/32,-.01],[-5/32,0,.75-1/64],'#363D3E')
    yield part('Right post',[6/32,-2/32,-.01],[11/32,0,.75-1/64],'#363D3E')


def models():
    pieces=list(geometry(Sources().frame(ART,STATE)))
    yield dict(type='cmu3DModel',id=UID,label='Salvage chute',status='draft',sourcePrototypes=[OWNER],
               referencePrototype=OWNER,referenceRsi=ART,referenceState=STATE,sourceDirections=1,
               placement='floor',sourceSpriteOffset='0,0',useEntityRotation=True,sourceSpriteRotates=True,
               parts=deepcopy(pieces),spriteStates={STATE:dict(frames=[dict(parts=pieces)],delays=[1])},
               description='See SOURCES_MAP_SCRAPCHUTES.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_scrapchutes.py',list(models()),parser.parse_args().check)
