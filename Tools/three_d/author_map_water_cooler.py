"""Model the single-bottle CM dispenser from its ordinary water_cooler print."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_water_cooler.yml'
RSI = '_RMC14/Structures/Furniture/water_cooler.rsi'


def cooler(pool):
    image = Sources().frame(RSI, 'water_cooler')
    y,x = np.indices((32,32))
    bottle = ((y < 15) & (x >= 12) & (x <= 18)) | ((y == 15) & (x >= 13) & (x <= 17))
    # Narrower outer chords give the inverted jug a rounded cross-section.
    profiles = [
        ('Bottle side', bottle & ((x == 12) | (x == 18)), -.047, .047),
        ('Bottle shoulder', bottle & ((x == 13) | (x == 17)), -.092, .092),
        ('Bottle centre', bottle, -.11, .11),
        ('Bottle socket', y <= 17, -.16, .17),
        ('Hot tap', (x == 14) & (y == 20), -.18, -.05),
        ('Cold tap', (x == 16) & (y == 20), -.18, -.05),
        ('Tap outlets', ((x == 14) | (x == 16)) & (y == 21), -.152, -.05),
        ('Cabinet uprights', (x <= 11) | (x >= 19), -.17, .17),
        ('Tap header', y == 18, -.17, .17),
        ('Drip tray', (y == 23) | (y == 24), -.19, .17),
        ('Dispenser recess', y < 23, -.054, .17),
        ('Lower cabinet', y >= 25, -.165, .17),
    ]
    backing = [
        part('Back of bottle socket',[-6/32,.112,15/21],[5/32,.17,19/21],'#9D9A93'),
        part('Tap mounting panel',[-3/32,-.052,9/21],[2/32,.17,11/21],'#9D9A93'),
    ]
    parts = assembly(pool,image,'Dispenser','water_cooler',0,profiles=profiles,pixels_per_tile=21,backing=backing)
    return dict(type='cmu3DModel',id='CMU3DMapWaterCooler',label='Water cooler',status='draft',
                sourcePrototypes=['RMCWaterCooler'], referencePrototype='RMCWaterCooler',referenceRsi=RSI,
                referenceState='water_cooler',sourceDirections=1,sourceSpriteOffset='0,0',parts=parts,
                spriteStates={'water_cooler':dict(frames=[dict(parts=parts)],delays=[1])},
                description='Single jug and recessed dual taps. See SOURCES_MAP_WATER_COOLER.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('WaterCooler',40850,40879,check)
    model = cooler(pool)
    pool.finish()
    export_batch(MODEL,'author_map_water_cooler.py',[model],check)
