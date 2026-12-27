"""Find overlapping stock screen paint at actual saved console positions."""
from itertools import combinations
import json

from architecture_hunter_gallery_inventory import GENERATED
from architecture_hunter_console_ensembles import SOURCE
from author_redux_coverage import Sources


def main():
    rows = json.loads((GENERATED / 'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    art = Sources()
    footprints = []
    for row in rows:
        direction = {None: 0, 'South': 0, 'North': 1, 'East': 2, 'West': 3}[row['spriteDirectionOverride']]
        frame = art.frame(SOURCE, row['visibleLayers'][0]['state'], direction).convert('RGBA')
        x, y = [round(32 * (p + d)) for p, d in zip(row['position'], row['spriteOffset'])]
        # All states share one 32-square canvas. Use doubled pixel-center coordinates.
        pixels = {(2*x + 2*i - frame.width + 1, 2*y - 2*j + frame.height - 1)
                  for j in range(frame.height) for i in range(frame.width) if frame.getpixel((i, j))[3]}
        footprints.append((row, pixels))
    pairs = []
    for (left, a), (right, b) in combinations(footprints, 2):
        if left['path'] != right['path'] or left['savedGrid'] != right['savedGrid']:
            continue
        shared = a & b
        if shared:
            pairs.append(dict(path=left['path'], grid=left['savedGrid'], uids=[left['uid'], right['uid']],
                              opaquePixels=[len(a), len(b)], overlappingPixels=len(shared)))
    result = dict(placements=len(rows), overlappingPairs=pairs,
                  note='Stock top-down paint intersection only. Depth and occlusion order require assembly review.')
    (GENERATED / 'architecture-hunter-console-overlap.json').write_text(json.dumps(result, indent=2) + '\n')
    print(len(rows), 'console placements;', len(pairs), 'overlapping pairs')


if __name__ == '__main__':
    main()
