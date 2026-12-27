"""Author mess trays, their compartment rims and the mapped prepared meals."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_prepared_meals.yml'
RSI = '_RMC14/Objects/Consumable/Food/prepared.rsi'
MEALS = {
    'CMMarinePreparedMealChicken': 'chicken',
    'CMMarinePreparedMealCornbread': 'cornbread',
    'CMMarinePreparedMealPasta': 'pasta',
    'CMMarinePreparedMealPizza': 'pizza',
    'CMMarinePreparedMealPork': 'pork',
    'CMMarinePreparedMealTofu': 'tofu',
    'RMCMarinePreparedMealFruitcake': 'fruit_cake',
    'RMCMarinePreparedMealGingerbread': 'gingerbread',
    'RMCMarinePreparedMealRCMFish': 'rmc_fish',
    'RMCMarinePreparedMealRCMKatsu': 'rmc_katsu',
    'RMCMarinePreparedMealRCMMeat': 'rmc_meat',
    'RMCMarinePreparedMealRCMSausage': 'rmc_sausage',
    'RMCMarinePreparedMealRCMTikka': 'rmc_tikka',
    'RMCTrayEmpty': 'mretray_empty',
}


def tray_sections(source, pixels, state):
    y, x = np.indices((32, 32))
    if state in ('gingerbread', 'fruit_cake'):
        # The two holiday illustrations use their own smaller rectangular dish.
        field = np.where(y >= 22, 1, 2)
        if state == 'fruit_cake':
            field[(y <= 18) & (x > 10) & (x < 25)] = 3
        else:
            field[(y <= 20) & (x > 10) & (x < 25)] = 1
            field[(y <= 20) & (x > 10) & (x < 25) &
                  ((pixels[:, :, 0] > 105) | (pixels[:, :, 1] > 90))] = 3
        return field, [('Dish', .042), ('Folded rim', .063), ('Dessert', .091)]

    rcm = state.startswith('rmc_')
    empty = np.asarray(source.frame(RSI, 'rmc_tray_empty' if rcm else 'mretray_empty'))
    field = np.ones((32, 32), dtype=int)
    if rcm:
        wells = (8 <= y) & (y <= 23) & (7 <= x) & (x <= 25) & (x != 13) & ((x < 13) | (y != 15))
        field[y > 24] = 2
    else:
        wells = (16 <= y) & (y <= 24) & (8 <= x) & (x <= 21) & (x != 14)
        field[y > 26] = 2
    field[wells] = 3
    # Match changed food pixels to the corresponding empty tray, including
    # portions crossing the dividers. Inset the raised center by one texel.
    food = np.any(pixels != empty, axis=2) & (empty[:, :, 3] > 0)
    inner = food.copy()
    for axis in (0, 1):
        for step in (-1, 1):
            inner &= np.roll(food, step, axis)
    field[food] = 4
    field[inner] = 5
    if state == 'tofu':
        field[y < 14] = 6
        field[(y < 14) & (x > 14)] = 7
    return field, [('Rolled rim and dividers', .068), ('Front lip', .049), ('Recessed well', .028),
                   ('Serving edge', .073), ('Serving center', .109), ('Flag staff', .158), ('Flag', .158)]


def author(check):
    source = Sources()
    pool = FixtureSurfaces('PreparedMeals', 52730, 52929, check, reuse_crops=True)
    models = []
    for proto, state in MEALS.items():
        label = 'Empty tray' if proto == 'RMCTrayEmpty' else state.replace('_', ' ').capitalize() + ' meal'
        pixels = np.asarray(source.frame(RSI, state))
        levels, sections = tray_sections(source, pixels, state)
        parts = cable_relief(pool, proto, pixels, levels, sections)
        for part in parts:
            if part['label'] == 'Flag':
                part['min'][2] = .146
        verify_top_projection(pool, parts, pixels, state)
        models.append(dict(type='cmu3DModel', id='CMU3DMap'+proto, label=label, status='draft',
                           sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=RSI,
                           referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                           sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                           parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                           description='See SOURCES_MAP_PREPARED_MEALS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_prepared_meals.py', models, check)
    y, x = np.indices((32, 32))
    probes = np.column_stack((x.ravel()-15.5, y.ravel()-15.5))/32
    for model in models:
        path = FIXTURE_OUTPUT / (model['id']+'.glb')
        roots, trace = placed_meshes(path, standalone=True)
        _, ink = trace(roots[None], probes, highest=True, srgb_factors=True)
        expected = np.asarray(source.frame(RSI, model['referenceState'])).reshape(-1, 4)
        painted = expected[:, 3] > 0
        assert np.array_equal(ink[:, 3], expected[:, 3]), model['id']
        assert np.array_equal(ink[painted], expected[painted]), model['id']
        print(model['id'], int(painted.sum()), 'matched painted pixels')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
