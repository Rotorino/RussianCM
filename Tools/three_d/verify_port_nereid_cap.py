"""Check the saved Port Nereid chair, wall and corporate cap in both GLB export modes."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from planet_placed_glb_check import placed_meshes


def check(path, stock):
    roots, trace = placed_meshes(path)
    cap = roots[22888]
    assert cap['extras']['modelId'] == 'CMU3DMapDarkCorporateCap'
    source = cap['extras']['sourcePosition']
    assert np.allclose(source, [30.374062, 96.84903, 0], atol=.000001, rtol=0)
    saved = np.array([source[0], -source[1]])
    position = np.array(cap['translation'])
    shift = position[[0, 2]] - saved
    y, x = np.indices((32, 32))
    centers = np.column_stack(((x.ravel() - 15.5) / 32, (y.ravel() - 15.5) / 32))
    colors = trace(cap, centers - shift, highest=True)[1].reshape(stock.shape)
    painted = stock[:, :, 3] > 0
    assert np.array_equal(colors[:, :, 3], stock[:, :, 3])
    assert np.array_equal(colors[painted], stock[painted])

    y, x = np.indices((128, 128))
    rays = np.column_stack(((x.ravel() - 63.5) / 128, (y.ravel() - 63.5) / 128))
    cap_intervals = []
    trace(cap, rays, highest=True, box_intervals=cap_intervals)
    checks = {}
    for uid, model in ((463, 'CMU3DFoldingChair'), (33844, 'CMU3DHybrisaRibbedWall')):
        neighbor = roots[uid]
        assert neighbor['extras']['modelId'] == model
        delta = position - neighbor['translation']
        intervals = []
        trace(neighbor, rays + delta[[0, 2]], highest=True, box_intervals=intervals)
        intersections = np.zeros(len(rays), dtype=bool)
        nearest_support = np.inf
        for low, high in cap_intervals:
            for bottom, top in intervals:
                shared = np.isfinite(low) & np.isfinite(top)
                if not shared.any():
                    continue
                overlap = np.minimum(high + delta[1], top) - np.maximum(low + delta[1], bottom)
                intersections |= shared & (overlap > .00001)
                gaps = (low + delta[1] - top)[shared]
                nearest_support = min(nearest_support, np.min(gaps[gaps >= 0], initial=np.inf))
        assert not intersections.any(), (path, uid, int(intersections.sum()))
        if uid == 463:
            assert abs(nearest_support - .002) < .00001
        checks[model] = {'intersectingRays': int(intersections.sum()),
                         'nearestSupportBelow': round(float(nearest_support), 6) if np.isfinite(nearest_support) else None}
    return {'paintedPixels': int(painted.sum()), 'transparentPixels': int((~painted).sum()),
            'renderShiftXZ': shift.round(6).tolist(), 'raysPerNeighbor': len(rays), 'neighbors': checks}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('regional', type=Path)
    parser.add_argument('whole', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[2] / 'Resources/Textures/_RMC14/Objects/Clothing/Head/PMC/hybrisa_cap.rsi/icon.png'
    with Image.open(source) as image:
        stock = np.asarray(image.convert('RGBA'))
    measurements = [check(path, stock) for path in (args.regional, args.whole)]
    assert measurements[0] == measurements[1]
    report = dict(measurements[0], sourceArtSha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  exportSha256={k: hashlib.sha256(p.read_bytes()).hexdigest()
                                for k, p in [('regional', args.regional), ('whole', args.whole)]})
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report))
