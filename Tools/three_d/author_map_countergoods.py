"""Loose doughnuts and discarded bottles on colony counters and decks."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_countergoods.yml'
OWNERS = {
    'RMCFoodDonut': ('_RMC14/Objects/Consumable/Food/donuts.rsi', 'donut1', 'Doughnut'),
    'BrokenBottle': ('Objects/Misc/broken_bottle.rsi', 'icon', 'Broken bottle'),
}


def sections(state):
    y, x = np.indices((32, 32))
    if state == 'donut1':
        radius = ((x - 15) / 10.5)**2 + ((y - 17) / 6.8)**2
        return np.select([radius < .046, radius < .11, radius < .27, radius < .52,
                          radius < .78, radius < .96], [1,2,3,4,5,6], 7), [
            ('Recess', .038), ('Inner edge', .077), ('Inner slope', .119), ('Icing', .144),
            ('Crown', .13), ('Outer edge', .095), ('Crust', .058)]
    assert state == 'icon'
    half = np.abs(x - 15.5)
    return np.select([y == 1, y == 2, y < 8, y == 8, half > 3, half > 2, y >= 20],
                     [1,2,3,4,5,6,7], 8), [
        ('Lip', .125), ('Collar', .136), ('Neck', .119), ('Shoulder', .168),
        ('Outside wall', .074), ('Curved glass', .166), ('Jagged rim', .182), ('Barrel', .208)]


def author(check):
    src = Sources()
    pool = FixtureSurfaces('CounterGoods', 36864, 53247, check, reuse_crops=True)
    entries = []
    for owner, (rsi, state, label) in OWNERS.items():
        image = src.frame(rsi, state)
        pixels = np.asarray(image)
        field, levels = sections(state)
        parts = []
        for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
            name, height = levels[region-1]
            face = pool.crop(owner + 'Facet' + str(i), image, rect)
            parts.append(box(name, rect, 0, height, '#FFFFFF', face))
        verify_top_projection(pool, parts, pixels, state)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapCounter'+owner, label=label, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface', parts=parts,
                            spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                            description='See SOURCES_MAP_COUNTERGOODS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_countergoods.py', entries, check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
