"""Dropped empty surgical tray and its mapped storage overlays."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_tray.yml'
RSI = '_RMC14/Objects/Storage/surgical_tray.rsi'
OWNER = 'RMCSurgicalTrayEmpty'
BASE = 'surgical_tray_base'


def author(check):
    pool = FixtureSurfaces('Tray', 36864, 53247, check, reuse_crops=True)
    src = Sources()
    y, x = np.indices((32, 32))
    field = np.select([y <= 14, y >= 23, (x < 5) | (x > 25)], [1, 2, 3], 4)
    levels = [('Back lip', .068), ('Front lip', .059), ('Side lip', .065), ('Well', .021)]
    base = src.frame(RSI, BASE)
    shell = []
    for i, (rect, region) in enumerate(rectangles(np.where(np.asarray(base)[:, :, 3], field, 0))):
        name, height = levels[region-1]
        ink = pool.crop('Tray'+str(i), base, rect)
        shell.append(box(name, rect, 0, height, '#FFFFFF', ink))
    poses = {}
    for state in (BASE, 'surgical_tray_cover', 'surgical_tray_empty'):
        parts = shell.copy()
        composite = base.copy()
        if state != BASE:
            layer = src.frame(RSI, state)
            composite.alpha_composite(layer)
            for i, (rect, _) in enumerate(rectangles(np.where(np.asarray(layer)[:, :, 3], 1, 0))):
                ink = pool.crop(('Cover' if state.endswith('cover') else 'Insert')+str(i), layer, rect)
                parts.append(box('Storage overlay', rect, .068, .076, '#FFFFFF', ink))
        verify_top_projection(pool, parts, np.asarray(composite), state)
        poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
    model = dict(type='cmu3DModel', id='CMU3DMapEmptySurgicalTray', label='Surgical tray', status='draft',
                 sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=RSI, referenceState=BASE,
                 sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                 placement='surface', parts=shell, spriteStates=poses, description='See SOURCES_MAP_TRAY.md.')
    pool.finish()
    export_batch(MODEL, 'author_map_tray.py', [model], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
