"""Loose Fiorina lapel pins. Worn layers stay with Clothing."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from author_cash_cutlery import rectangles
from author_loose_tools import box
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_pins.yml'
RSI = 'Clothing/Neck/Misc/pins.rsi'
PREFIX = 'CMU3DMapLapelPin'
BINDINGS = {
    'aro': 'Aromantic', 'asex': 'Asexual', 'autism': 'Autism', 'bi': 'Bisexual',
    'lgbt': 'LGBT', 'les': 'Lesbian', 'non': 'NonBinary', 'pan': 'Pansexual', 'trans': 'Trans',
}


def pin(pool, state, image):
    pixels = np.asarray(image)
    mask = pixels[:, :, 3] > 0
    core = mask.copy()
    for axis in (0, 1):
        for step in (-1, 1):
            core &= np.roll(mask, step, axis=axis)
    # Limit support contacts to painted areas of the pin, including the two
    # openings of the infinity symbol and the rounded corners on circular pins.
    parts = []
    levels = [('Beveled rim', .018), ('Enamel', .027)]
    for i, (rect, region) in enumerate(rectangles(np.where(mask, 1 + core.astype(int), 0))):
        label, height = levels[region - 1]
        face = pool.crop(BINDINGS[state] + 'Face' + str(i), image, rect)
        parts.append(box(label, rect, 0, height, '#FFFFFF', face))
    verify_top_projection(pool, parts, pixels, state)
    return parts


def author(check):
    pool = FixtureSurfaces('Pins', 36864, 53247, check, reuse_crops=True)
    src = Sources()
    entries = []
    for state, name in BINDINGS.items():
        owner = 'ClothingNeck' + name + 'Pin'
        parts = pin(pool, state, src.frame(RSI, state))
        entries.append(dict(type='cmu3DModel', id=PREFIX + name, label=name + ' pin',
                            status='draft', sourcePrototypes=[owner], referencePrototype=owner,
                            referenceRsi=RSI, referenceState=state, sourceDirections=1,
                            sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                            placement='surface', parts=parts,
                            spriteStates={state: dict(frames=[dict(parts=parts)], delays=[1])},
                            description='Dropped lapel pin. See SOURCES_MAP_PINS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_pins.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
