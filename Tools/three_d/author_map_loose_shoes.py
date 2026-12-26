"""Author loose footwear from the dropped icon, including the pinned ship display."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection


MODEL = bm.WORLD_SOURCE / 'cmu_map_loose_shoes.yml'
SHOES = (
    ('AU14LACNBoots', 'CMU14/Clothing/LACN/LACNRedux/Infantry/NonCamo/LACNbootsbrown.rsi',
     ['AU14LACNBoots']),
    ('HunterDisplayBoots', 'CMU14/HunterShip/obj/items/clothing/shoes.rsi',
     ['CMUHunterShipPlacedClothingShoesBootsCombatSwatSouthOffsetNeg9x0']),
    ('ClothingShoesClown', 'Clothing/Shoes/Specific/clown.rsi',
     ['ClothingShoesClown']),
    ('ClothingShoesGaloshes', 'Clothing/Shoes/Specific/galoshes.rsi',
     ['ClothingShoesGaloshes', 'RMCShoesGaloshes']),
    ('RMCShoesOrange', '_RMC14/Objects/Clothing/Shoes/Sneakers/orange.rsi',
     ['RMCShoesOrange']),
    ('RMCShoesSandals', '_RMC14/Objects/Clothing/Shoes/Misc/sandals.rsi',
     ['RMCShoesSandals']),
)


def profile(name, image):
    y, x = np.indices((32, 32))
    field = np.ones((32, 32), int)
    if name == 'ClothingShoesClown':
        field[y < 24] = 2
        field[(y < 23) & ((x < 9) | (x > 21))] = 3
        return field, [('Rubber sole', .028), ('Upper', .062), ('Rounded toe', .084)]
    if name == 'RMCShoesSandals':
        field[((x + y >= 26) & (x + y <= 28)) | ((x + y >= 34) & (x + y <= 36))] = 2
        return field, [('Footbed', .023), ('Straps', .057)]
    if name in ('ClothingShoesGaloshes', 'RMCShoesOrange'):
        field[y < 20] = 2
        field[(x >= 11) & (y < 17)] = 3
        field[(x >= 11) & (y < 13)] = 4
        height = .146 if name == 'ClothingShoesGaloshes' else .089
        return field, [('Sole', .029), ('Toe', .065), ('Ankle', height), ('Cuff', height + .012)]
    # The rear boot starts two rows above the right boot.
    front = x >= 16 - np.maximum(0, y - 17) // 2
    row = y - image.getbbox()[1] - front * 2
    field[row < (14 if name == 'HunterDisplayBoots' else 12)] = 2
    field[row < 10] = 3
    field[row < 4] = 4
    light = np.asarray(image)[:, :, :3].astype(int).sum(axis=2)
    field[(row >= 1) & (row < 4) & (light < 120)] = 5
    return field, [('Sole', .039), ('Instep', .105), ('Shaft', .181), ('Collar', .206), ('Opening', .144)]


def models(pool):
    source = Sources()
    for key, rsi, owners in SHOES:
        pinned = key == 'HunterDisplayBoots'
        state = 'swat' if pinned else 'icon'
        image = source.frame(rsi, state)
        parts = cable_relief(pool, key, np.asarray(image), *profile(key, image))
        verify_top_projection(pool, parts, np.asarray(image), key)
        pose = (dict(sourcePinnedFacing=True, referenceDirection=0, sourceSpriteOffset='-0.2813,0',
                     groundOffset='-0.2813,0') if pinned else
                dict(sourceSpriteRotates=True, useEntityRotation=True, sourceSpriteOffset='0,0'))
        model_id = 'CMU3DHunterShelfDisplayBoots' if pinned else 'CMU3DMap' + key
        yield dict(type='cmu3DModel', id=model_id, label=key + ' dropped', status='draft',
                   sourcePrototypes=owners, referencePrototype=owners[0], referenceRsi=rsi,
                   referenceState=state, sourceDirections=1, placement='surface', parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                   description='See SOURCES_MAP_LOOSE_SHOES.md.', **pose)


def author(check):
    pool = FixtureSurfaces('LooseShoes', 52924, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_loose_shoes.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
