"""Build the four lit decorative candles and the unlit RMC wax forms."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces
from candle_states import CANDLES, RSI

MODEL = bm.WORLD_SOURCE / 'cmu_map_candles.yml'
RMC = '_RMC14/Objects/Misc/candles.rsi'


def tinted_wax(image, tint):
    # Apply the stock layer modulation in linear space before taking crops.
    pixels = np.array(image)
    rgb = np.asarray([bm.linear(v / 255) for v in bytes.fromhex(tint[1:])])
    values = pixels[:, :, :3] / 255.
    linear = np.where(values <= .04045, values / 12.92, ((values + .055) / 1.055) ** 2.4) * rgb
    pixels[:, :, :3] = np.rint(np.where(linear <= .0031308, linear * 12.92,
                                          1.055 * linear ** (1 / 2.4) - .055) * 255)
    return Image.fromarray(pixels)


def wax(pool, image, name, state):
    x0, y0, x1, bottom = image.getbbox()
    y, x = np.indices((32,32))
    if state == 'candle4':
        profiles = [('Wick', y == y0, -.012, .012), ('Melted stem', y < 18, -.044, .044),
                    ('Wax pool', y >= 18, -.095, .095)]
    else:
        radius = (x1-x0)/64
        profiles = [('Wick', y < y0 + (1 if state == 'candle-small' else 2), -.012, .012),
                    ('Rounded flank', (x == x0) | (x == x1-1), -radius*.61, radius*.61),
                    ('Wax column', y >= 0, -radius, radius)]
    return assembly(pool, image, name, state, 0, profiles=profiles, pixels_per_tile=32)


def flame(pool, name, image, bottom, index):
    parts = []
    for i, rect in enumerate(alpha_rectangles(image)):
        l, t, r, b = rect
        surface = pool.crop(f'{name}Fire{index}Patch{i}', image, rect)
        front = -.088 if name != 'CandleBlueSmallInfinite' else -.057
        shape = part('Flame', [(l-16)/32,front,(bottom-b)/32], [(r-16)/32,.012,(bottom-t)/32],
                     '#FFFFFF', surface=surface, surfaceAxis='XZ')
        shape['unshaded'] = True
        parts.append(shape)
    return parts


def models(pool):
    source = Sources()
    for owner, (state, tint, fire) in CANDLES.items():
        image = tinted_wax(source.frame(RSI, state), tint)
        body = wax(pool, image, owner, state)
        delays = next(s['delays'][0] for s in source.metadata[RSI]['states'] if s['name'] == fire)
        frames = [dict(parts=body + flame(pool, owner, source.frame(RSI, fire, frame=i), image.getbbox()[3], i))
                  for i in range(len(delays))]
        yield candle(owner, RSI, fire, frames, delays)
    for owner, state in [('RMCCandle','candle1'), ('RMCCandle4','candle4')]:
        body = wax(pool, source.frame(RMC, state), owner, state)
        yield candle(owner, RMC, state, [dict(parts=body)], [1])


def candle(owner, rsi, state, frames, delays):
    return dict(type='cmu3DModel', id='CMU3DMap'+owner, label=owner, status='draft',
                sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0', placement='surface',
                parts=frames[0]['parts'], spriteStates={state:dict(frames=frames, delays=delays)},
                description='See SOURCES_MAP_CANDLES.md.')


def author(check):
    pool = FixtureSurfaces('Candles', 52774, 52949, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_candles.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
