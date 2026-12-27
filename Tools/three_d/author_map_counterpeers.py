"""Stock empty glass dropper."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_counterpeers.yml'
GLASS='Objects/Specific/Chemistry/dropper.rsi'


def geometry(image):
    for x,y,r,b,c in runs(image):
        # Round bulb and stem. Keep the transparent glass single-sided.
        thin=y in (13,17)
        top=.035 if x>=13 else .054 if thin else .082
        yield part(f'Pipette {x}.{y}',[(x-16)/32,(16-b)/32,0],[(r-16)/32,(16-y)/32,top],
                   '#'+bytes(c).hex().upper(),**({'singleSided':True} if c[3]!=255 else {}))


def models():
    pieces=list(geometry(Sources().frame(GLASS,'dropper',0)))
    yield dict(type='cmu3DModel',id='CMU3DMapShipGlassDropper',label='Counter dropper',status='draft',
               sourcePrototypes=['Dropper'],referencePrototype='Dropper',referenceRsi=GLASS,referenceState='dropper',
               referenceDirection=0,sourceDirections=1,sourceSpriteOffset='0,0',
               sourcePinnedFacing=False,sourceSpriteRotates=True,useEntityRotation=True,
               placement='surface',parts=deepcopy(pieces),
               spriteStates={'dropper':dict(frames=[dict(parts=pieces)],delays=[1])},
               description='See SOURCES_MAP_COUNTERPEERS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_counterpeers.py',list(models()),parser.parse_args().check)
