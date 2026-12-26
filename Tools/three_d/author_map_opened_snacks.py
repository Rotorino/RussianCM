"""Unwrapped snacks using the open food states, separate from sealed packages."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_opened_snacks.yml'
RSI = '_RMC14/Objects/Consumable/Food/packaged.rsi'
OWNERS = {'RMCFoodSnackHotdog':'open-hotdog', 'RMCFoodSnackBurrito':'open-burrito'}


def author(check):
    pool = FixtureSurfaces('OpenedSnacks', 51183, 51201, check, reuse_crops=True)
    source = Sources()
    y,x = np.indices((32,32))
    entries = []
    for owner,state in OWNERS.items():
        pixels = np.asarray(source.frame(RSI,state))
        field = np.ones((32,32), dtype=int)
        if state == 'open-hotdog':
            field[(y == 18) | (y == 20) | (y == 23)] = 2
            field[(y == 19) | ((y == 20) & ((x == 10) | (x == 23)))] = 3
            field[((y == 21) | (y == 22)) & (x >= 11) & (x <= 22)] = 4
            levels = [('Lower crust',.044), ('Split bun',.092), ('Frankfurter',.115), ('Bun crown',.127)]
        else:
            field[(x <= 8) | (x >= 23)] = 2
            field[(x >= 9) & (x <= 22) & (y >= 16) & (y <= 19)] = 3
            field[(x >= 9) & (x <= 22) & (y == 17)] = 4
            levels = [('Folded edge',.051), ('Exposed filling',.074), ('Tortilla',.104), ('Roll crown',.129)]
        parts = cable_relief(pool, owner, pixels, field, levels)
        verify_top_projection(pool, parts, pixels, owner)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapOpened'+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=RSI,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset=[0,0],
                            description='See SOURCES_MAP_OPENED_SNACKS.md for open food credits.',
                            placement='surface', sourceSpriteRotates=True, useEntityRotation=True,
                            parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])}))
    pool.finish()
    export_batch(MODEL, 'author_map_opened_snacks.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
