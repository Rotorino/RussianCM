"""CMU14: build upright lighter bodies, hinged lids and separate flame animation."""
import argparse
import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces
from lighter_states import OWNERS, COLORS

MODEL = bm.WORLD_SOURCE / 'cmu_map_lighters.yml'


def body(pool, image, owner, state):
    y, x = np.indices((32,32))
    if owner == 'RMCLighter':
        profiles = [
            ('Wheel', (y < 15) & (x >= 15), -.05, .05),
            ('Guard', y < 15, -.039, .039),
            ('Rolled edge', (x == 12) | (x == 17), -.042, .042),
            ('Colored reservoir', y >= 15, -.0625, .0625),
        ]
    else:
        profiles = [
            ('Swing lid', (x < 12) & (y < 17) & (state == 'open'), -.063, .063),
            ('Chimney', (y < 16) & (state == 'open'), -.044, .044),
            ('Top cap', y < 16, -.066, .066),
            ('Hinge seam', y == 16, -.058, .058),
            ('Chamfer', (x == 11) | (x == 20), -.052, .052),
            ('Metal case', y >= 17, -.066, .066),
        ]
    assert image.getbbox()[3] == 25
    return assembly(pool, image, owner + state.replace('_',''), state, 0, profiles=profiles, pixels_per_tile=32)


def flame(pool, owner, image, index):
    result = []
    for i, rect in enumerate(alpha_rectangles(image)):
        l, t, r, b = rect
        surface = pool.crop(f'{owner}Flame{index}Patch{i}', image, rect)
        piece = part('Flame', [(l-16)/32,-.073,(25-b)/32], [(r-16)/32,.012,(25-t)/32],
                     '#FFFFFF', surface=surface, surfaceAxis='XZ')
        piece['unshaded'] = True
        result.append(piece)
    return result


def author(check):
    pool = FixtureSurfaces('Lighters', 49798, 53247, check, reuse_crops=True)
    source = Sources()
    models = []
    for owner, rsi in OWNERS.items():
        cheap = owner == 'RMCLighter'
        states = {}
        for state in (list(COLORS) + [s+'_on' for s in COLORS] if cheap else ['closed','open']):
            pieces = body(pool, source.frame(rsi, state), owner, state)
            states[state] = dict(frames=[dict(parts=pieces)], delays=[1])
        first = next(iter(states))
        active = first if cheap else 'open'
        base = states[active]['frames'][0]['parts']
        delays = next(s['delays'][0] for s in source.metadata[rsi]['states'] if s['name']=='lighter_flame')
        frames = [dict(parts=base + flame(pool, owner, source.frame(rsi, 'lighter_flame', 0, i), i))
                  for i in range(len(delays))]
        states['lighter_flame'] = dict(frames=frames, delays=delays)
        models.append(dict(type='cmu3DModel', id='CMU3DMap'+owner, label=owner, status='draft',
                           sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                           referenceState=first, sourceDirections=1, sourceSpriteOffset=[0,0],
                           description='Upright pocket lighter. See SOURCES_MAP_LIGHTERS.md.',
                           placement='surface', sourceSpriteRotates=True, useEntityRotation=True,
                           parts=states[first]['frames'][0]['parts'], spriteStates=states))
    pool.finish()
    export_batch(MODEL, 'author_map_lighters.py', models, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
