"""Author the two wheeled RMC generator sets from their static source prints."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_portable_generators.yml'
RSI = '_RMC14/Structures/Power/generators.rsi'


def generators(pool):
    source = Sources()
    y, x = np.indices((32, 32))
    wheel = ((x - 7.5) / 7)**2 + ((y - 24.5) / 6.7)**2 <= 1
    profiles = [
        ('Front wheel', wheel, -.40, -.25),
        ('Stand', (y >= 25) & (x >= 23) & (x <= 24), -.32, -.23),
        ('Guard uprights', (x <= 1) | ((x >= 27) & (x <= 28)), -.37, .32),
        ('Rear guard', x >= 29, .23, .37),
        ('Tank cover', y <= 9, -.27, .30),
        ('Tank seam', y <= 12, -.29, .31),
        ('Engine ribs', (y <= 15) & (x >= 9) & (x <= 24), -.29, .25),
        ('Control panel', (y >= 18) & (y <= 21) & (x >= 14) & (x <= 26), -.34, .19),
        ('Lower frame', y >= 22, -.31, .32),
        ('Engine block', y >= 10, -.23, .28),
    ]
    # The rear wheel follows the front tire silhouette. Its axle runs through
    # the machine, and the stand carries the opposite end of the frame.
    for prototype, family, state in [('RMCPortableGenerator', 'Pacman', 'portgen0'),
                                     ('RMCPortableGenerator2', 'SuperPacman', 'portgen1')]:
        image = source.frame(RSI, state)
        bottom = image.getbbox()[3]
        rear_wheel = [part('Rear wheel', [(left-16)/32,.24,(bottom-b)/32],
                           [(right-16)/32,.39,(bottom-top)/32], '#282628')
                      for (left,top,right,b),_ in rectangles(wheel & (np.asarray(image)[:,:,3] == 255))]
        axle = part('Wheel axle', [-.3125,-.25,.14], [-.25,.24,.20], '#383638')
        # Include the unseen hardware in the same depth-ordered projection check.
        parts = assembly(pool, image, family, state, 0, profiles=profiles, pixels_per_tile=32,
                         backing=[*rear_wheel, axle])
        yield dict(type='cmu3DModel', id='CMU3DMap'+family+'Generator', label=family+' portable generator',
                   # CMU14 prior: status='draft', sourcePrototypes=[prototype], referencePrototype=prototype,
                   status='draft', sourcePrototypes=[prototype, 'CMUGeneratorPortableOrochi'] if state == 'portgen1' else [prototype],
                   referencePrototype=prototype,
                   referenceRsi=RSI, referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                   parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                   description='Wheeled generator with tubular guard and fuel tank. See SOURCES_MAP_PORTABLE_GENERATORS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('PortableGenerators', 41500, 41549, check)
    models = list(generators(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_portable_generators.py', models, check)
