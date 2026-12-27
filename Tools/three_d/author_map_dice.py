"""The six stock gaming dice and their drawstring bag."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from dice_states import DICE, RSI

MODEL = bm.WORLD_SOURCE / 'cmu_map_dice.yml'


def profile(sides):
    # Pixel coordinates follow the stock silhouettes. Numerals change only the
    # painted finish, keeping the supporting footprint invariant across rolls.
    y, x = np.indices((32, 32))
    if sides == 0:
        return (np.select([y <= 11, y <= 13, y <= 16, (x <= 11) | (x >= 20) | (y >= 23)],
                          [1, 2, 3, 4], 5),
                [('Open rim', .121), ('Gathered neck', .082), ('Drawstring', .109),
                 ('Folded seam', .096), ('Pouch', .155)])
    if sides == 6:
        # The source cube shows two side faces meeting below the upper face.
        top = y <= 16 - np.abs(x-15)*.5
        return (np.select([top, x <= 15], [1, 2], 3),
                [('Upper face', .278), ('Left bevel', .228), ('Right bevel', .218)])
    if sides == 4:
        level = np.clip((21-y)//3+1, 1, 4)
    elif sides == 8:
        level = np.clip(5-(np.abs(x-16)+np.abs(y-15))//2, 1, 4)
    elif sides == 10:
        level = np.clip(5-(np.abs(2*x-32)+np.abs(y-16))//4, 1, 4)
    elif sides == 12:
        level = np.clip(6-np.maximum(np.abs(x-15), np.abs(y-16))//2, 1, 4)
    else:
        level = np.clip(6-(np.abs(x-15)+np.abs(y-15))//2, 1, 4)
    return level, [('Lower facets', .117), ('Edge facets', .179), ('Shoulders', .229), ('Crown', .284)]


def models(pool):
    source = Sources()
    for owner, sides in [*DICE.items(), ('DiceBag', 0)]:
        states = ['dicebag'] if not sides else [f'd{sides}_{face}' for face in
                                              (range(10) if sides == 10 else range(1, sides+1))]
        default = states[0] if sides in (0, 10) else states[-1]
        poses = {}
        field, sections = profile(sides)
        for state in states:
            pixels = np.asarray(source.frame(RSI, state))
            parts = cable_relief(pool, state.replace('_','Face'), pixels, field, sections)
            verify_top_projection(pool, parts, pixels, state)
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id='CMU3DMap'+owner, label=owner, status='draft',
                   referencePrototype=owner, sourcePrototypes=[owner], referenceRsi=RSI, referenceState=default,
                   sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=not sides,
                   useEntityRotation=not sides, placement='surface', spriteStates=poses,
                   parts=poses[default]['frames'][0]['parts'], description='See SOURCES_MAP_DICE.md.')


def author(check):
    pool = FixtureSurfaces('Dice', 49798, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_dice.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
