"""Author the dropped hydroponics bag from its single storage icon."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

RSI = '_RMC14/Objects/Storage/plant_bag.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_plant_bag.yml'


def plant_bag(pool):
    pixels = np.asarray(Sources().frame(RSI, 'icon'))
    y, x = np.indices(pixels.shape[:2])
    # Follow the diagonal seam between the green side and pale front pocket.
    seam = 18 - np.maximum(y - 13, 0) // 2
    regions = np.select([y < 9, y < 13, y >= 24, x < seam], [1, 2, 3, 4], default=5)
    sections = [('Carry loops', .085), ('Gathered mouth', .135), ('Bottom seam', .07),
                ('Folded side panel', .159), ('Front pocket', .182)]
    parts = cable_relief(pool, 'Dropped', pixels, regions, sections)
    verify_top_projection(pool, parts, pixels, 'Dropped plant bag')
    return dict(type='cmu3DModel', id='CMU3DMapPlantBag', status='draft', label='Plant bag',
                sourcePrototypes=['RMCStoragePlantBag'], referencePrototype='RMCStoragePlantBag',
                referenceRsi=RSI, referenceState='icon', sourceDirections=1, sourceSpriteOffset='0,0',
                sourceSpriteRotates=True, useEntityRotation=True, placement='surface', parts=parts,
                spriteStates={'icon': dict(delays=[1], frames=[dict(parts=parts)])},
                description='See SOURCES_MAP_PLANT_BAG.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('PlantBag', 48800, 48819, check)
    model = plant_bag(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_plant_bag.py', [model], check)
