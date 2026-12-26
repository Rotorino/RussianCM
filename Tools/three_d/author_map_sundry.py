"""Loose maintenance jacks and closed field meal packages."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_sundry.yml'
STOCK = {
    'AU14MaintenanceJack': ('CMU14/Objects/Tools/maintenance_jack.rsi', 'icon'),
    'RMCMaintenanceJack': ('_RMC14/Objects/Tools/maintenance_jack.rsi', 'icon'),
    'RMCMRECLF': ('_RMC14/Objects/Consumable/Food/mre_clf.rsi', 'closed'),
}


def shape(src, pool, owner, rsi, state):
    image = src.frame(rsi, state)
    y, x = np.indices((32, 32))
    if state == 'closed':
        field = np.select([y <= 11, y >= 23, (x <= 8) | (x >= 24), x+y < 30, (x-y) > 1],
                          [1,2,3,4,5], 6)
        levels = [('Seal', .073), ('Fold', .067), ('Tucked ends', .084), ('Seam', .105),
                  ('Top panel', .127), ('Pouch', .116)]
    else:
        field = np.select([x-y >= 16, y-x >= 16, x+y < 30, x+y > 33, y > 18],
                          [1,2,3,4,5], 6)
        levels = [('Grip', .083), ('Toe', .049), ('Edge', .052), ('Rail', .061),
                  ('Collar', .091), ('Spine', .074)]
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
    pool = FixtureSurfaces('Sundry', 36864, 53247, check, reuse_crops=True)
    entries = []
    for owner, (rsi, state) in STOCK.items():
        parts = shape(src, pool, owner, rsi, state)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapSundry'+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                            parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                            description='See SOURCES_MAP_SUNDRY.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_sundry.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
