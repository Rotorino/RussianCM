"""Whole cakes and seven mapped dessert appearances including tinted filling."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_map_drops import glow
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_cake.yml'
RSI = 'Objects/Consumable/Food/Baked/cake.rsi'
FILLING = 'alpha-slice-filling'
RECIPES = {
    'FoodCakeAppleSlice': ('plain-slice', '#ff4300'),
    'FoodCakeLemonSlice': ('plain-slice', '#ffff00'),
    'FoodCakeOrangeSlice': ('plain-slice', '#ff9900'),
    'FoodCakeCheeseSlice': ('cheese-slice', None),
    'FoodCakeVanillaSlice': ('vanilla-slice', None),
    'FoodCakeVanilla': ('vanilla', None),
    'FoodCakePumpkin': ('pumpkinspice', None),
}


def shape(src, pool, owner, state, tint):
    image = src.frame(RSI, state)
    if tint:
        # Like other sprite overlays, the filling multiplies in linear space.
        image = glow(image, src.frame(RSI, FILLING), tint)
    y, x = np.indices((32, 32))
    if owner.endswith('Slice'):
        top = image.getbbox()[1]
        field = np.select([y <= top + 1, y > top + 7, x <= 10], [1, 2, 3], 4)
        levels = [('Icing', .163), ('Point', .134), ('Crust', .142), ('Wedge', .152)]
    else:
        edge = ((x-15.5)/11.5)**2 + ((y-16)/8.5)**2
        field = np.select([edge > .93, edge > .65, edge > .45], [1, 2, 3], 4)
        levels = [('Outer rim', .199), ('Glaze', .225), ('Inner rim', .238), ('Centre', .228)]
    pixels = np.asarray(image)
    parts = []
    for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
        name, height = levels[region-1]
        face = pool.crop(owner+'Facet'+str(i), image, rect)
        parts.append(box(name, rect, 0, height, '#FFFFFF', face))
    verify_top_projection(pool, parts, pixels, owner)
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Cake', 36864, 53247, check, reuse_crops=True)
    entries = []
    for owner, (state, tint) in RECIPES.items():
        parts = shape(src, pool, owner, state, tint)
        entries.append(dict(type='cmu3DModel', id='CMU3DMap'+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=RSI,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                            parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                            description='See SOURCES_MAP_CAKE.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_cake.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
