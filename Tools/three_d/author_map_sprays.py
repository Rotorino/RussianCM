"""Dropped hydroponic bottles. Both fixed states are independent of solution volume."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from author_cash_cutlery import rectangles
from author_map_utility_machinery import verify_front_projection
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_sprays.yml'
RSI = 'Objects/Tools/Hydroponics/sprays.rsi'
PREFIX = 'CMU3DMapGarden'
BINDINGS = {'plantbgone': 'PlantBGoneSpray', 'weedspray': 'WeedSpray'}


def bottle(pool, state, image):
    pixels = np.asarray(image)
    y, x = np.indices((32, 32))
    if state == 'plantbgone':
        field = np.select([y <= 8, (x <= 13) & (y <= 11), y <= 12, y <= 14,
                           y == 21, (x == 13) | (x == 19)], [1, 2, 3, 4, 5, 6], 7)
        levels = [('Pump', .021), ('Trigger', .014), ('Neck', .032), ('Shoulder', .057),
                  ('Foot', .055), ('Chamfer', .043), ('Body', .062)]
    else:
        field = np.select([y <= 9, y == 10, y <= 12, y >= 21, (x == 13) | (x == 19),
                           (x == 14) | (x == 18)], [1, 2, 3, 4, 5, 6], 7)
        levels = [('Spray tube', .017), ('Stem', .041), ('Dome', .071), ('Rim', .064),
                  ('Outer wall', .046), ('Shoulder', .078), ('Body', .092)]
    parts = []
    bottom = image.getbbox()[3]
    for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
        label, depth = levels[region - 1]
        l, t, r, b = rect
        low = [(l - 16) / 32, -depth, (bottom - b) / 32]
        high = [(r - 16) / 32, depth, (bottom - t) / 32]
        face = pool.crop('Bottle' + BINDINGS[state] + 'Panel' + str(i), image, rect)
        parts.append(part(label, low, high, '#FFFFFF', surface=face, surfaceAxis='XZ'))
    verify_front_projection(pool, parts, image, 32, 'Bottle' + BINDINGS[state])
    return parts


def author(check):
    pool = FixtureSurfaces('Sprays', 36864, 53247, check, reuse_crops=True)
    src = Sources()
    entries = []
    for state, name in BINDINGS.items():
        owner = name
        parts = bottle(pool, state, src.frame(RSI, state))
        entries.append(dict(type='cmu3DModel', id=PREFIX + name, label=name,
                            status='draft', sourcePrototypes=[owner], referencePrototype=owner,
                            referenceRsi=RSI, referenceState=state, sourceDirections=1,
                            sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                            placement='surface', parts=parts,
                            spriteStates={state: dict(frames=[dict(parts=parts)], delays=[1])},
                            description='Hydroponic spray. See SOURCES_MAP_SPRAYS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_sprays.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
