"""Source-painted drums with stepped shells, rolled rims and enamel details."""
import argparse
from copy import deepcopy
from math import sqrt

import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_steeldrums.yml'
ART = '_RMC14/Structures/barrels.rsi'
COLORS = ('Red', 'Blue', 'Green', 'White')


def geometry(image):
    # Minimize solid panels under the 128-part limit. A rectangular region can
    # split along a seam or take an opaque base with narrower raised details.
    assert image.getbbox() == (7, 3, 25, 30)
    image = image.crop(image.getbbox())
    colors = sorted(c for _, c in image.getcolors() if c[3])
    assert all(c[3] == 255 for c in colors)
    pixels = np.array(image)
    h, w = pixels.shape[:2]
    codes = np.zeros((h, w), int)
    for i, color in enumerate(colors, 1):
        codes[(pixels == color).all(2)] = i
    tables = {}
    for a in range(1, h + 1):
        for b in range(1, w + 1):
            if a == b == 1:
                cost = (codes[:, :, None] != np.arange(len(colors) + 1)).astype('int16')
            else:
                cost = np.full((h+1-a, w+1-b, len(colors)+1), 2048, dtype='int16')
                for i in range(1, a):
                    np.minimum(cost, tables[i, b][:h+1-a] + tables[a-i, b][i:], out=cost)
                for i in range(1, b):
                    np.minimum(cost, tables[a, i][:, :w+1-b] + tables[a, b-i][:, i:], out=cost)
                solid = np.lib.stride_tricks.sliding_window_view(codes, (a, b)).min((2, 3)) != 0
                np.minimum(cost, np.where(solid[:, :, None], 1 + cost.min(-1, keepdims=True), 2048), out=cost)
            tables[a, b] = cost

    def emit(x, y, a, b, bg=0, depth=0):
        costs = tables[a, b][y, x]
        count = costs[bg]
        if not count:
            return
        # Prefer narrow shell staves where several cuts have the same cost.
        for i in range(1, b):
            if tables[a, i][y, x, bg] + tables[a, b-i][y, x+i, bg] == count:
                yield from emit(x, y, a, i, bg, depth)
                yield from emit(x+i, y, a, b-i, bg, depth)
                return
        for i in range(1, a):
            if tables[i, b][y, x, bg] + tables[a-i, b][y+i, x, bg] == count:
                yield from emit(x, y, i, b, bg, depth)
                yield from emit(x, y+i, a-i, b, bg, depth)
                return
        color = int(costs[1:].argmin()) + 1
        assert costs[color] + 1 == count and codes[y:y+a, x:x+b].all()
        left, right = x - 9, x + b - 9
        radius = 8.4 if y >= 10 and y+a <= 16 else 9
        front = depth + .09 if bg else sqrt(radius**2 - ((left + right) / 2)**2)
        rear = -depth if bg else front
        label = 'Enamel' if bg else 'Rolled steel' if radius == 9 else 'Drum shell'
        yield part(label, [left/32, -front/32, (h-y-a)/32],
                   [right/32, rear/32, (h-y)/32], '#%02X%02X%02X' % colors[color-1][:3])
        yield from emit(x, y, a, b, color, front)

    yield from emit(0, 0, h, w)


def models():
    src = Sources()
    for color in COLORS:
        owner = 'AU14BuildBarrel' + color
        state = 'barrel_' + color.lower()
        parts = list(geometry(src.frame(ART, state)))
        assert len(parts) <= 128
        yield dict(type='cmu3DModel', id='CMU3DMapSteelDrum' + color, status='draft',
                   label=color + ' construction drum', sourcePrototypes=[owner],
                   referencePrototype=owner, referenceRsi=ART, referenceState=state,
                   sourceDirections=1, referenceDirection=0, sourceSpriteOffset='0,0',
                   useEntityRotation=False, sourceSpriteRotates=False, placement='floor',
                   spriteStates={state: dict(frames=[dict(parts=deepcopy(parts))], delays=[1])},
                   parts=parts, description='See SOURCES_MAP_STEELDRUMS.md.')


def author(check):
    export_batch(MODEL, 'author_map_steeldrums.py', list(models()), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
