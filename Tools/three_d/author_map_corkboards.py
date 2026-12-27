# CMU14
"""Static stock notice board with its transparent empty paper layer."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_corkboards.yml'
ART = 'Structures/Wallmounts/noticeboard.rsi'
OWNER = 'NoticeBoard'
ID = 'CMU3DMapCorkBoard'
STATE = 'noticeboard'
BACKINGS = ['CMWallSolarisReinforced','WallWood','RMCWallPrisonReinforced']


def models():
    source = Sources()
    assert not source.frame(ART,'notice-0').getbbox()
    parts = []
    for l,t,r,b,color in runs(source.frame(ART,STATE)):
        assert color[3] == 255
        if color[0] == color[1]:
            label,front = 'Fastener',-.579
        elif l < 4 or t < 9 or r > 28 or b > 23:
            label,front = 'Raised wooden frame',-.572
        else:
            label,front = 'Cork panel',-.552
        parts.append(part(label, [(l-16)/32,front,1.80+(16-b)/32],
                          [(r-16)/32,-.501,1.80+(16-t)/32], '#%02X%02X%02X'%color[:3]))
    yield dict(type='cmu3DModel', id=ID, status='draft', label='Notice board', sourcePrototypes=[OWNER],
               referencePrototype=OWNER, referenceRsi=ART, referenceState=STATE, sourceDirections=1,
               sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True, wallMounted=True,
               fitInsideWall=True, backWallMountTargets=BACKINGS, parts=parts,
               spriteStates={STATE:dict(frames=[dict(parts=parts)],delays=[1])},
               description='Fixed wood frame and fasteners. See SOURCES_MAP_CORKBOARDS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(MODEL, 'author_map_corkboards.py', models(), parser.parse_args().check)
