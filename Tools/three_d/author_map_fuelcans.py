"""Upright jerry cans with stock left and right spouts and capped necks."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from author_cash_cutlery import rectangles
from author_map_utility_machinery import verify_front_projection
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_fuelcans.yml'
RSI = '_RMC14/Objects/Misc/fuel_can.rsi'
PREFIX = 'CMU3DMapFuelCan'
BINDINGS = {'can_' + str(i): str(i) for i in range(1, 5)}


def can(pool, state, image):
    pixels = np.asarray(image)
    y, x = np.indices((32, 32))
    # Work in the left-spout orientation. The two capped variants have no
    # pixels above the neck and retain the same shoulder and handle.
    if state in ('can_2', 'can_4'):
        x = 31 - x
    field = np.select([y < 8, (y < 13) & (x < 12), (y < 13) & (x >= 16),
                       y < 15, y >= 23, (x == 7) | (x == 25), (x == 15) | (x == 16)],
                      [1, 2, 3, 4, 5, 6, 7], 8)
    levels = [('Spout', .031), ('Filler neck', .064), ('Grip', .045),
              ('Shoulder', .088), ('Base seam', .106), ('Side seam', .091),
              ('Pressed rib', .105), ('Tank', .101)]
    parts = []
    bottom = image.getbbox()[3]
    for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
        label, depth = levels[region - 1]
        l, t, r, b = rect
        low = [(l - 16) / 32, -depth, (bottom - b) / 32]
        high = [(r - 16) / 32, depth, (bottom - t) / 32]
        face = pool.crop('Can' + BINDINGS[state] + 'Panel' + str(i), image, rect)
        parts.append(part(label, low, high, '#FFFFFF', surface=face, surfaceAxis='XZ'))
    verify_front_projection(pool, parts, image, 32, 'FuelCan' + BINDINGS[state])
    return parts


def author(check):
    pool = FixtureSurfaces('FuelCans', 36864, 53247, check, reuse_crops=True)
    src = Sources()
    entries = []
    for state, name in BINDINGS.items():
        owner = 'RMCFuelCan' + ('' if name == '1' else name)
        parts = can(pool, state, src.frame(RSI, state))
        entries.append(dict(type='cmu3DModel', id=PREFIX + name, label='Fuel can ' + name,
                            status='draft', sourcePrototypes=[owner], referencePrototype=owner,
                            referenceRsi=RSI, referenceState=state, sourceDirections=1,
                            sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                            placement='surface', parts=parts,
                            spriteStates={state: dict(frames=[dict(parts=parts)], delays=[1])},
                            description='Jerry can. See SOURCES_MAP_FUELCANS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_fuelcans.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
