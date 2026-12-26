"""Model the two decorative security robot replicas saved on CMU maps."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_robot_showcases.yml'
RSI = 'Structures/Decoration/showcase.rsi'
FAMILIES = {'ShowcaseRobot': 'showcase_1', 'ShowcaseRobotMarauder': 'showcase_4'}


def models(pool):
    source = Sources()
    y, x = np.indices((32, 32))
    for prototype, state in FAMILIES.items():
        image = source.frame(RSI, state)
        if prototype == 'ShowcaseRobot':
            profiles = [('Sensor mask', y < 6, -.12, .12), ('Shoulders', y < 11, -.14, .14),
                        ('Forearms', (y < 20) & ((x < 11) | (x > 20)), -.16, .085),
                        ('Torso', y < 18, -.15, .14), ('Legs', y < 25, -.10, .11)]
        else:
            profiles = [('Armored canopy', y < 4, -.19, .185),
                        ('Shoulder plates', (y < 14) & ((x < 10) | (x > 19)), -.22, .19),
                        ('Armored chest', y < 13, -.19, .20), ('Lower arms', (y < 21) & (x > 20), -.20, .14),
                        ('Leg armor', y < 25, -.15, .16)]
        profiles = [('Plinth foot', y >= 29, -.35, .35), ('Plinth step', y >= 27, -.29, .29),
                    ('Display deck', y >= 25, -.245, .245), *profiles]
        parts = assembly(pool, image, prototype, state, 0, profiles=profiles, pixels_per_tile=24)
        if prototype == 'ShowcaseRobot':
            # The saved displays are enclosed by directional sills whose inner
            # faces are 0.38 tiles from center. Fit the complete 32px replica
            # inside that bay without cropping the artwork or narrowing its feet.
            for piece in parts:
                for key in ('min','max'):
                    piece[key] = [value*.75 for value in piece[key]]
        yield dict(type='cmu3DModel', id='CMU3DMap'+prototype, label=prototype, status='draft',
                   sourcePrototypes=[prototype], referencePrototype=prototype, referenceRsi=RSI,
                   referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                   parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                   description='Decorative robot replica on its stepped display base. See SOURCES_MAP_ROBOT_SHOWCASES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('RobotShowcases', 45600, 45649, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_robot_showcases.py', entries, check)
