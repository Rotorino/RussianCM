"""Check the assembled vent-to-cover drawing order directly in the private GLBs."""
import argparse
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_transformers import painted_pixels
from planet_placed_glb_check import placed_meshes


def main(directory):
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites = {p['id']: p.get('sprite') for p in catalog['prototypes']}
    housings = json.loads((GENERATED/'architecture-hunter-transformers.json').read_bytes())['placements']
    consoles = json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    vents = {(v['path'], v['uid']): v for v in consoles}
    art = Sources()
    rows = []
    for path in sorted({h['path'] for h in housings}):
        for mode in ('region', 'whole'):
            nodes, trace = placed_meshes(directory/f'{Path(path).stem}-{mode}.glb')
            def depths(uid, points):
                node = nodes[uid]
                x, h, z = node['translation']
                heights, _ = trace(node, points - [x, z], highest=True)
                return heights + h
            for h in (h for h in housings if h['path'] == path and h['mode'] == mode):
                cover = painted_pixels(art, sprites[h['prototype']], h['position'], 0)
                for uid, expected in h['vents'].items():
                    v = vents[path, int(uid)]
                    grille = painted_pixels(art, sprites[v['prototype']], v['position'], 1)
                    shared = sorted(cover.keys() & grille.keys())
                    assert len(shared) == expected['sharedPixels'] and int(uid) == expected['expectedFront']
                    coords = (np.array(shared) + .5) / [32, -32]
                    clearance = depths(int(uid), coords) - depths(h['uid'], coords)
                    assert np.isfinite(clearance).all() and np.all(clearance > 1e-6), (path, mode, uid)
                    rows.append(dict(path=path, mode=mode, transformer=h['uid'], vent=int(uid),
                                     frontPixels=len(shared), minimumFrontDifference=float(clearance.min())))
    assert len(rows) == 24
    regional = [r for r in rows if r['mode'] == 'region']
    whole = [r for r in rows if r['mode'] == 'whole']
    for a, b in zip(regional, whole, strict=True):
        assert (a['path'], a['transformer'], a['vent'], a['frontPixels']) == (
            b['path'], b['transformer'], b['vent'], b['frontPixels'])
        assert abs(a['minimumFrontDifference'] - b['minimumFrontDifference']) < 1e-6, (a, b)
    (GENERATED/'architecture-hunter-generator-layer-fit.json').write_text(
        json.dumps(dict(placements=rows), indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    main(parser.parse_args().directory)
