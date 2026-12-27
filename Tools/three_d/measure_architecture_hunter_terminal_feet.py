"""Find a common mirrored support footprint for the two Hunter table terminals."""
import argparse
import json
from pathlib import Path

import numpy as np

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes


def common_rectangle(mask):
    best = (0, None)
    for top in range(len(mask)):
        columns = mask[top].copy()
        for bottom in range(top, len(mask)):
            columns &= mask[bottom]
            edges = np.flatnonzero(np.diff(np.r_[False, columns, False]))
            for left, right in edges.reshape(-1, 2):
                area = (right-left)*(bottom-top+1)
                if area > best[0]:
                    best = (area, [int(left), top, int(right), bottom+1])
    return best[1]


def main(meshes):
    rows = json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    rows = [r for r in rows if r['context'].startswith('Reinforced end table')]
    assert len(rows) == 2
    art = Sources()
    masks = []
    samples = []
    for mode in ('region', 'whole'):
        nodes, trace = placed_meshes(meshes/f'end-tables-{mode}.glb')
        for row in rows:
            east = row['spriteDirectionOverride'] == 'East'
            frame = np.asarray(art.frame(SOURCE, 'terminal', 2 if east else 3))
            ys, xs = np.where(frame[:,:,3] > 0)
            cx, cy = np.add(row['position'], row['spriteOffset'])
            host, = [n['uid'] for n in row['neighbors']['paintedCenter'] if n['uid'] in nodes]
            x, h, z = nodes[host]['translation']
            probes = np.c_[cx-x+(xs-15.5)/32, -cy-z+(ys-15.5)/32]
            top, _ = trace(nodes[host], probes, highest=True)
            mask = np.zeros((32,32), bool)
            mask[ys,xs] = np.isclose(top+h, .86, atol=.00001)
            masks.append(mask if east else np.fliplr(mask))
            samples.append(dict(uid=row['uid'], table=host, mode=mode, east=east,
                                centroid=[float(xs.mean()+.5),float(ys.mean()+.5)]))
    assert all(np.array_equal(a,b) for a,b in zip(masks[:2], masks[2:]))
    l,t,r,b = common_rectangle(np.logical_and.reduce(masks))
    for sample in samples:
        left,right = (l,r) if sample.pop('east') else (32-r,32-l)
        x,y = sample['centroid']
        sample.update(pixelEdges=[left,t,right,b], marginToCentroidPixels=min(x-left,right-x,y-t,b-y))
        assert sample['marginToCentroidPixels'] > 0
    result = dict(placements=samples, supportedPixels=(r-l)*(b-t), deckTop=.86,
                  note='Inferred common mirrored foot. Its footprint is inside the visible stock silhouette and reaches each saved tabletop under every pixel center. The centroid uses equal weight per opaque pixel.')
    (GENERATED/'architecture-hunter-terminal-feet.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('meshes', type=Path)
    main(parser.parse_args().meshes)
