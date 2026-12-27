"""Build dropped raw cuts from the meat RSI, including its plant and spoiled variants."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from author_loose_tools import box
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_raw_food.yml'
RSI = 'Objects/Consumable/Food/meat.rsi'
# Peak heights in tiles. Aliases in a row share the full dropped frame.
CUTS = {
    'plain': (.136, ['FoodMeat', 'FoodMeatHuman', 'FoodMeatRat']),
    'bear': (.145, ['FoodMeatBear']),
    'bird': (.126, ['FoodMeatChicken', 'FoodMeatPenguin']),
    'corgi': (.118, ['FoodMeatCorgi']),
    'crab': (.102, ['FoodMeatCrab']),
    'fish': (.098, ['FoodMeatFish']),
    'lizard': (.114, ['FoodMeatLizard']),
    'plant': (.118, ['FoodMeatPlant']),
    'rotten': (.116, ['FoodMeatRotten']),
    'snake': (.105, ['FoodMeatSnake']),
    'spider': (.120, ['FoodMeatSpider']),
    'tomato': (.105, ['FoodMeatTomato']),
    'xeno': (.134, ['FoodMeatXeno']),
}


def models(pool):
    source = Sources()
    for state, (height, prototypes) in CUTS.items():
        pixels = np.asarray(source.frame(RSI, state))
        meta = next(s for s in source.metadata[RSI]['states'] if s['name'] == state)
        delays = meta.get('delays', [[1]])[0]
        images = [np.asarray(source.frame(RSI, state, frame=i)) for i in range(len(delays))]
        if state == 'rotten':
            # Four opaque black pixels travel over a stationary cut. Recover
            # the original surface from frames in which each pixel is clear.
            pixels = pixels.copy()
            for image in images:
                clear = (image[:, :, :3] != 0).any(axis=2) | (image[:, :, 3] == 0)
                pixels[clear] = image[clear]
            assert not ((pixels[:, :, :3] == 0).all(axis=2) & (pixels[:, :, 3] > 0)).any()
        assert set(np.unique(pixels[:, :, 3])) == {0,255}
        interior = pixels[:, :, 3] > 0
        levels = interior.astype(int)
        # Inset successive contours from the painted edge, so narrow lobes
        # taper independently and openings reach through the modeled cut.
        for _ in range(3):
            padded = np.pad(interior, 1)
            interior = (interior & padded[1:-1, :-2] & padded[1:-1, 2:] &
                        padded[:-2, 1:-1] & padded[2:, 1:-1])
            levels += interior
        sections = [('Tapered edge', .31*height), ('Outer cut', .64*height),
                    ('Inner cut', .85*height), ('Center', height)]
        parts = cable_relief(pool, state.title(), pixels, levels, sections)
        frames = []
        for image in images:
            frame = list(parts)
            if state == 'rotten':
                flies = (image[:, :, :3] == 0).all(axis=2) & (image[:, :, 3] > 0)
                assert flies.sum() == 4
                for y, x in np.argwhere(flies):
                    frame.append(box('fly', (int(x), int(y), int(x)+1, int(y)+1),
                                     height+.04, height+.05, '#000000'))
            verify_top_projection(pool, frame, image, state)
            frames.append(dict(parts=frame))
        yield dict(type='cmu3DModel', id='CMU3DMapRawFood'+state.title(), label=prototypes[0],
                   status='draft', sourcePrototypes=prototypes, referencePrototype=prototypes[0],
                   referenceRsi=RSI, referenceState=state, sourceDirections=1,
                   sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                   placement='surface', parts=frames[0]['parts'], spriteStates={state: dict(delays=delays, frames=frames)},
                   description='Dropped source frame with tapered cut edges. See SOURCES_MAP_RAW_FOOD.md.')


def check_triangles(entries):
    source = Sources()
    y, x = np.indices((32, 32))
    probes = np.column_stack(((x.ravel()-15.5)/32, (y.ravel()-15.5)/32))
    painted = 0
    for model in entries:
        state = model['referenceState']
        delays = model['spriteStates'][state]['delays']
        path = FIXTURE_OUTPUT / (model['id'] + '.glb')
        time = 0
        for frame, delay in enumerate(delays):
            roots, trace = placed_meshes(path, standalone=True, animation=state if len(delays)>1 else None,
                                         seconds=time+delay/2)
            _, rgba = trace(roots[None], probes, highest=True)
            expected = np.asarray(source.frame(RSI, state, frame=frame))
            visible = expected[:, :, 3] > 0
            actual = rgba.reshape(expected.shape)
            assert np.array_equal(actual[:, :, 3], expected[:, :, 3]), (state, frame)
            assert np.array_equal(actual[visible], expected[visible]), (state, frame)
            painted += int(visible.sum())
            time += delay
    print(f'{painted} painted samples matched the emitted triangles')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('RawFood', 49220, 49319, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_raw_food.py', entries, check)
    if check:
        check_triangles(entries)
