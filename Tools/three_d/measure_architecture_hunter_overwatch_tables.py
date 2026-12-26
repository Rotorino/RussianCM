"""Measure the four main-deck Hunter console footprints against their saved table pair."""
import json
from hashlib import sha256

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources


def main():
    path = 'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip/huntership.yml'
    _, records = scene.read_map(bm.ROOT / path)
    catalog = json.loads((GENERATED / 'all-maps/inventory.json').read_bytes())
    sprites = {p['id']: p.get('sprite') for p in catalog['prototypes']}
    source = bm.WORLD_SOURCE / 'colony_architecture_hunter_tables.yml'
    tables = {ref: model for _, group in bm.model_files(source) for model in group
              for ref in model.get('sourcePrototypes', [])}
    art = Sources()
    sites = []
    pairs = []

    def pivot(uid):
        return np.array(scene.finite_vector(records[uid]['components']['Transform']['pos']))

    for pair in (((203745, 204440), (202123, 204473)), ((202124, 204441), (202125, 204474))):
        masks = []
        for uid, host in pair:
            sprite = sprites[records[uid]['prototype']]
            layer, = sprite['layers']
            assert layer['state'] == 'overwatch' and sprite['overrideDir'] == 'South'
            assert np.array_equal(pivot(uid), pivot(host))
            rsi = sprite['sprite']
            art.frame(rsi, 'overwatch')
            state = next(s for s in art.metadata[rsi]['states'] if s['name'] == 'overwatch')
            delays, = state.get('delays', [[1]])
            center = np.rint((pivot(uid) + scene.finite_vector(sprite['offset'])) * 32).astype(int)
            footprints = []
            for frame in range(len(delays)):
                image = np.asarray(art.frame(rsi, 'overwatch', frame=frame))
                y, x = np.nonzero(image[:, :, 3])
                coords = zip((center[0] + x - 16).tolist(), (center[1] + 15 - y).tolist())
                footprints.append(dict(zip(coords, map(bytes, image[y, x]))))
            masks.append(footprints)
            persistent = set.intersection(*(set(frame) for frame in footprints))
            contact = {}
            for _, table in pair:
                model = tables[records[table]['prototype']]
                origin = pivot(table)
                spans = [(scene.finite_vector(part['min'], 3), scene.finite_vector(part['max'], 3))
                         for part in model['parts'] if part['label'] in model['supportSurfaces']]
                supported = [(x, y) for x, y in persistent
                             if any(lo[0] <= (x + .5)/32-origin[0] < hi[0] and
                                    lo[1] <= (y + .5)/32-origin[1] < hi[1] for lo, hi in spans)]
                contact[table] = dict(samples=len(supported), topHeights=sorted({hi[2] for _, hi in spans}))
            sites.append(dict(uid=uid, host=host, prototype=records[uid]['prototype'], rsi=rsi,
                              frameCount=len(delays), persistentArtPixels=len(persistent), tableCoverage=contact))
        shared = [(a, b, a.keys() & b.keys()) for a in masks[0] for b in masks[1]]
        overlaps = [len(points) for _, _, points in shared]
        color_differences = [sum(a[p] != b[p] for p in points) for a, b, points in shared]
        pairs.append(dict(consoles=[uid for uid, _ in pair], frameCombinations=len(overlaps),
                          minimumSharedPixels=min(overlaps), maximumSharedPixels=max(overlaps),
                          minimumDifferentColors=min(color_differences), maximumDifferentColors=max(color_differences)))
    report = dict(path=path, saveSha256=sha256((bm.ROOT / path).read_bytes()).hexdigest(),
                  tableSourceSha256=sha256(source.read_bytes()).hexdigest(), placements=sites, pairs=pairs,
                  scope='Persistent console artwork over the authored support surfaces at the actual saved table poses. These areas bound possible foot locations; final feet and wall clearance require mesh replay.')
    (GENERATED / 'architecture-hunter-overwatch-tables.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
