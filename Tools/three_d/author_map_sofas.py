"""Upholstered seats from four directional source views."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_sofas.yml'
RSI = '_RMC14/Structures/Furniture/Couches/sofa.rsi'
STOCK = {'RMCSofa': 'sofa', 'RMCSofaBlack': 'sofa_black'}


def upholstery(pool, src, key, state, direction):
    front = src.frame(RSI, state, direction)
    back = src.frame(RSI, state, direction ^ 1).transpose(0)
    pixels = np.asarray(front)
    assert np.array_equal(pixels[:, :, 3], np.asarray(back)[:, :, 3])
    bottom = front.getbbox()[3]
    y, x = np.indices((32, 32))
    if direction < 2:
        edge = (x <= 4) | (x >= 27)
        field = np.select([y < 9, edge & (y >= 11), y < 20, y < 29], [1,2,3,4], 5)
        pieces = [('Head roll', .16, .39), ('Arm', -.36, .38), ('Backrest', .135, .37),
                  ('Seat cushion', -.37, .37), ('Base', -.335, .34)]
        if direction == 1:
            pieces = [(label, -b, -a) for label, a, b in pieces]
    else:
        if direction == 3:
            x = 31-x
        field = np.select([x < 6, y < 20, y < 27], [1,2,3], 4)
        pieces = [('Backrest', -.405, .405), ('Arm', -.48, .48),
                  ('Seat cushion', -.457, .457), ('Base', -.43, .43)]
    parts = []
    for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
        l, t, r, b = rect
        name, near, far = pieces[region-1]
        x0, x1 = (l-16)/32, (r-16)/32
        z0, z1 = (bottom-b)/32, (bottom-t)/32
        color = '#%02X%02X%02X' % tuple(np.median(pixels[t:b, l:r, :3], axis=(0,1)).astype(int))
        parts.append(part(name, [x0, near, z0], [x1, far, z1], color))
        for face, image, a, b in [('Front', front, near-.001, near), ('Reverse', back, far, far+.001)]:
            ink = pool.crop(key+face+str(i), image, rect)
            parts.append(part(name+' '+face, [x0, a, z0], [x1, b, z1], '#FFFFFF', surface=ink, surfaceAxis='XZ'))
    return parts


def author(check):
    pool = FixtureSurfaces('Sofas', 36864, 53247, check, reuse_crops=True)
    src = Sources()
    entries = []
    for owner, state in STOCK.items():
        ids = ['CMU3DMapSeat'+owner+face for face in ('South','North','East','West')]
        for i, key in enumerate(ids):
            parts = upholstery(pool, src, key, state, i)
            entries.append(dict(type='cmu3DModel', id=key, label=state+' upholstery', status='draft',
                                sourcePrototypes=[owner] if i==0 else [], referencePrototype=owner,
                                referenceRsi=RSI, referenceState=state, sourceSpriteOffset='0,0',
                                sourceDirections=4, referenceDirection=i, directionalModels=ids,
                                yawOffset=RSI_YAW_OFFSET[i], parts=parts,
                                spriteStates={state: dict(frames=[dict(parts=parts)], delays=[1])},
                                description='See SOURCES_MAP_SOFAS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_sofas.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
