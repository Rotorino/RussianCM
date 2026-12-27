# CMU14
"""Printed dartboard with shallow relief and the three stock stand feet."""
import argparse

import numpy as np

import build_models as bm
from author_map_supplycloth import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_dartboards.yml'
ART = 'Objects/Fun/Darts/target.rsi'
STATE = 'target_dart'
# Paint order allows lower rings to continue below opaque foreground wedges.
ORDER = (
    (96, 74, 71),
    (237, 0, 0),
    (176, 0, 0),
    (54, 218, 118),
    (227, 214, 187),
    (215, 202, 176),
    (0, 176, 69),
    (58, 41, 39),
    (107, 50, 21),
    (52, 37, 35),
    (156, 92, 59),
    (37, 26, 24),
    (63, 24, 12),
    (79, 55, 52),
    (191, 136, 102),
    (101, 71, 68),
)


def models():
    raw = np.array(Sources().frame(ART,STATE))
    hidden = np.zeros((32,32),bool)
    parts = []
    for i,rgb in enumerate(ORDER):
        mask = (raw==(*rgb,255)).all(2)
        for l,t,r,b in rectangles(mask,hidden|mask):
            parts.append(part('Board relief',[(l-16)/32,-.596+i*.001,1.45+(16-b)/32],
                              [(r-16)/32,-.501,1.45+(16-t)/32],'#%02X%02X%02X'%rgb))
        hidden |= mask
    assert np.array_equal(hidden,raw[:,:,3]>0)
    yield dict(type='cmu3DModel',id='CMU3DMapDartBoard',label='Dartboard',status='draft',
               sourcePrototypes=['TargetDarts'],referencePrototype='TargetDarts',referenceRsi=ART,
               referenceState=STATE,sourceDirections=1,sourceSpriteOffset='0,0',
               wallMounted=True, fitInsideWall=True,
               backWallMountTargets=['CMWallSolaris','WallWood','CMWallSolarisRock'],
               parts=parts,spriteStates={STATE:dict(frames=[dict(parts=parts)],delays=[1])},
               description='See SOURCES_MAP_DARTBOARDS.md for the board and support profile.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_dartboards.py',list(models()),parser.parse_args().check)
