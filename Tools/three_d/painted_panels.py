"""Exact nested rectangular solids for painted metal and gauge inlays."""
import numpy as np


def painted_panels(image):
    """Yield x, y, width, height, RGBA and inlay level in backing-first order."""
    # Minimize solid panels under the 128-part limit. A rectangular region can
    # split along a seam or take an opaque base with narrower raised details.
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
        # Prefer narrow columns where several cuts have the same cost.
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
        yield x, y, b, a, colors[color-1], depth
        yield from emit(x, y, a, b, color, depth+1)

    yield from emit(0, 0, h, w)
