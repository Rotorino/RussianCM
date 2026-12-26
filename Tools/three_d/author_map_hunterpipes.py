"""Fixed-direction Hunter deck pipe castings. Stock paint comes from AtmosPipeColor."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_hunterpipes.yml'
ROOT = 'CMU14/HunterShip/obj/pipes/'
PREFIX = 'CMUHunterShipObjStructurePipesStandard'


def models():
    src = Sources()
    for facing, index in [('West', 3), ('NorthEast', 6), ('SouthEast', 4), ('East', 2)]:
        tee = facing == 'East'
        file = 'manifold' if tee else 'pipes'
        art = ROOT + file + '.rsi'
        state = 'map' if tee else 'intact'
        owner = PREFIX + ('ManifoldHiddenMap' if tee else 'SimpleHiddenIntact') + facing
        frame = src.frame(art, state, index)
        parts = []
        for l, t, r, b, c in runs(frame):
            # Five-pixel barrel. Keep the cast center proud of the exposed outer edges.
            horizontal = 13 <= t < b <= 18
            vertical = 13 <= l < r <= 18
            inset = max(min(t-13,18-b) if horizontal else 0,
                        min(l-13,18-r) if vertical else 0)
            z = (.09375, .140625, .15625)[inset]
            parts.append(part(f'Casting {l}.{t}', [(l-16)/32, (16-b)/32, 0],
                              [(r-16)/32, (16-t)/32, z], '#%02X%02X%02X' % c[:3]))
        yield dict(type='cmu3DModel', id='CMU3DMapHunterPipe'+facing, status='draft',
                   label='Hunter pipe '+facing, sourcePrototypes=[owner], referencePrototype=owner,
                   referenceRsi=art, referenceState=state, referenceDirection=index,
                   sourceDirections=4 if tee else 8, useEntityRotation=False,
                   placement='floor', parts=parts, description='See SOURCES_MAP_HUNTERPIPES.md.')


def author(check):
    export_batch(MODEL, 'author_map_hunterpipes.py', list(models()), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
