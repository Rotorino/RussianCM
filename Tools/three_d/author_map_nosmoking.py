# CMU14 - saved fixture artwork and contact validation.
"""Red and gray prohibition plaque, retaining each cut-out in the original sign."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_nosmoking.yml'
RSI = '_RMC14/Structures/decals.rsi'
OWNER = 'CMPosterNoSmoking'
ID = 'CMU3DMapNoSmoking'
# CMU14 - add the backing types found on all other saved maps.
# CMU14 prior: BACKING = ['RCMWallShivaReinforcedFab','RMCWallHybrisa','RMCWallHybrisaResearch','RMCWallHybrisaMedical']
BACKING = ['RCMWallShivaReinforcedFab','RMCWallHybrisa','RMCWallHybrisaResearch','RMCWallHybrisaMedical',
           'CMUWallCharonsCrucible', 'RMCWallKutjevo', 'RMCWallKutjevoHull']


def sign():
    image = Sources().frame(RSI,'nosmoking')
    parts = []
    for l,t,r,b,color in runs(image):
        rim = color[0] > color[1] * 2
        label = 'Raised red enamel' if rim else 'Plate'
        parts.append(part(f'{label} {l}.{t}', [(l-16)/32, -.514 if rim else -.512, 1.9+(16-b)/32],
                          [(r-16)/32, -.501, 1.9+(16-t)/32], '#%02X%02X%02X%02X' % color))
    return dict(type='cmu3DModel',id=ID,label='No smoking',status='draft',
                sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=RSI,
                referenceState='nosmoking',sourceDirections=1,wallMounted=True,fitInsideWall=True,
                useEntityRotation=True,backWallMountTargets=BACKING,parts=parts,
                description='Cut sign with raised enamel. See SOURCES_MAP_NOSMOKING.md.')


def author(check):
    export_batch(MODEL,'author_map_nosmoking.py',[sign()],check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
