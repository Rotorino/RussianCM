"""Dropped canteens and curved pocket flasks."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_flasks.yml'
RSI = '_RMC14/Objects/Consumable/Drinks/canteen.rsi'
STOCK = {
    'CMCanteen': (RSI, 'canteen'),
    'CMMetalFlask': (RSI, 'flask'),
    'CMMarineFlask': (RSI, 'flask_marine'),
    'CMWEYAFlask': (RSI, 'flask_we_ya'),
}


def shape(src, pool, owner, rsi, state):
    image = src.frame(rsi, state)
    y, x = np.indices((32, 32))
    if state == 'canteen':
        field = np.select([y < 12, y == 12, y <= 14, y == 24, (x < 13) | (x > 18), y == 17],
                          [1,2,3,4,5,6], 7)
        levels = [('Cap', .081), ('Neck', .065), ('Shoulder', .093), ('Foot', .071),
                  ('Pouch', .106), ('Strap', .137), ('Body', .126)]
    else:
        field = np.select([(y <= 12) & (abs(x-15) < 2), y <= 12, y == 21,
                           abs(x-15) == 4, abs(x-15) == 3], [1,2,3,4,5], 6)
        levels = [('Cap', .062), ('Shoulder', .053), ('Foot', .051), ('Edge', .042),
                  ('Side', .061), ('Body', .070)]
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
    pool = FixtureSurfaces('Flasks', 36864, 53247, check, reuse_crops=True)
    entries = []
    for owner, (rsi, state) in STOCK.items():
        parts = shape(src, pool, owner, rsi, state)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapSundry'+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                            parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                            description='See SOURCES_MAP_FLASKS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_flasks.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
