"""Author the uncut and divided cheese and dough world sprites."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_baking_ingredients.yml'
RSI = 'Objects/Consumable/Food/ingredients.rsi'
FOODS = (
    ('FoodCheese', 'Cheese wheel', 'cheesewheel', .22),
    ('FoodCheeseSlice', 'Cheese wedge', 'cheesewedge', .16),
    ('FoodDough', 'Dough ball', 'dough', .18),
    ('FoodDoughSlice', 'Dough portion', 'dough-slice', .098),
)


def relief(pixels, cheese, height):
    # Inset each ring independently around the tapered tip or rounded edge.
    inside = pixels[:, :, 3] > 0
    levels = inside.astype(int)
    for _ in range(3):
        padded = np.pad(inside, 1)
        inside = (inside & padded[1:-1, :-2] & padded[1:-1, 2:] &
                  padded[:-2, 1:-1] & padded[2:, 1:-1])
        levels += inside
    if cheese:
        return np.minimum(levels, 2), [('Rind bevel', height-.018), ('Cut face', height)]
    return levels, [('Floured edge', height*.3), ('Outer fold', height*.6),
                    ('Inner fold', height*.85), ('Crown', height)]


def author(check):
    source = Sources()
    pool = FixtureSurfaces('BakingIngredients', 52600, 52649, check, reuse_crops=True)
    models = []
    for proto, label, state, height in FOODS:
        pixels = np.asarray(source.frame(RSI, state))
        levels, sections = relief(pixels, proto.startswith('FoodCheese'), height)
        parts = cable_relief(pool, proto, pixels, levels, sections)
        verify_top_projection(pool, parts, pixels, state)
        models.append(dict(type='cmu3DModel', id='CMU3DMap'+proto, label=label, status='draft',
                           sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=RSI,
                           referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                           sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                           parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                           description='See SOURCES_MAP_BAKING_INGREDIENTS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_baking_ingredients.py', models, check)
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
