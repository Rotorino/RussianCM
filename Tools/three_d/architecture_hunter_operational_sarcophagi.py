"""Record saved operational sarcophagi, their adjacent tray cells and stored entities."""
from collections import defaultdict
import json
from math import floor

import build_models as bm
import numpy as np
import scene
from author_redux_coverage import Sources
from architecture_hunter_gallery_inventory import GENERATED


def main():
    queue = json.loads((GENERATED / 'architecture-ship-assembly-queue.json').read_bytes())
    catalog = {r['id']: r for r in json.loads((GENERATED / 'all-maps/inventory.json').read_bytes())['prototypes']}
    targets = defaultdict(list)
    for group in queue['placements'].values():
        for path, uid, ref in group:
            if 'StructureSarcophagusSarcophagus1' in ref:
                targets[path].append((uid, ref))
    art = Sources()
    def painted_pixels(sprite, state, extra_offset=(0., 0.)):
        src = sprite['sprite']
        first = art.frame(src, state)
        meta = next(st for st in art.metadata[src]['states'] if st['name'] == state)
        direction = {'North': 1, 'South': 0, 'East': 2, 'West': 3}.get(sprite.get('overrideDir'), 0)
        frame = art.frame(src, state, direction) if direction and meta.get('directions', 1) > 1 else first
        ox, oy = scene.finite_vector(sprite.get('offset', '0,0'))
        rgba = np.asarray(frame)
        yy, xx = np.where(rgba[:, :, 3] > 0)
        positions = zip(xx - frame.width // 2 + round((ox + extra_offset[0]) * 32),
                        frame.height // 2 - yy + round((oy + extra_offset[1]) * 32))
        return {key: bytes(color) for key, color in zip(positions, rgba[yy, xx])}
    rows = []
    for path, entries in targets.items():
        _, records = scene.read_map(bm.ROOT / path)
        cells = defaultdict(list)
        children = defaultdict(list)
        for uid, record in records.items():
            xf = record['components'].get('Transform', {})
            if 'parent' not in xf:
                continue
            x, y = scene.finite_vector(xf.get('pos', '0,0'))
            item = dict(uid=uid, prototype=record['prototype'])
            cells[xf['parent'], floor(x), floor(y)].append(item)
            children[xf['parent']].append(item)
        for uid, ref in entries:
            rec = records[uid]
            assert rec['prototype'] == ref
            components = rec['components']
            xf = components['Transform']
            x, y = scene.finite_vector(xf['pos'])
            sprite = {**catalog[ref]['sprite'], **components.get('Sprite', {})}
            base, tray = sprite['layers']
            tx, ty = scene.finite_vector(tray['offset'])
            assert tray['state'] == 'sarcomat'
            shells = {state: painted_pixels(sprite, state) for state in ('sarcophagus1', 'sarcophagus0')}
            shells['openTray'] = painted_pixels(sprite, tray['state'], (tx, ty))
            closed, opened = shells['sarcophagus1'], shells['sarcophagus0']
            changed = {pixel for pixel in closed.keys() | opened if closed.get(pixel) != opened.get(pixel)}
            props = []
            for item in cells[xf['parent'],floor(x),floor(y)]:
                if item['uid'] == uid or 'Floor' in item['prototype']:
                    continue
                prop = catalog[item['prototype']]['sprite']
                assert len(prop['layers']) == 1
                state = prop['layers'][0]['state']
                prop_x, prop_y = scene.finite_vector(records[item['uid']]['components']['Transform']['pos'])
                pixels = painted_pixels(prop, state, (prop_x - x, prop_y - y))
                props.append(dict(**item, state=state, pixels=len(pixels),
                                  overlap={k: len(v.keys() & pixels) for k, v in shells.items()},
                                  overChangingPaint=len(changed & pixels.keys())))
            rows.append(dict(changedCasePixels=len(changed), projectedProps=props, path=path, uid=uid, prototype=ref, position=[x, y],
                             savedStorage=components.get('EntityStorage', {}), savedAppearance=components.get('Appearance', {}),
                             direction=sprite.get('overrideDir'), offset=sprite.get('offset'), baseLayer=base, trayLayer=tray,
                             baseCell=cells[xf['parent'],floor(x),floor(y)],
                             trayCell=cells[xf['parent'],floor(x+tx),floor(y+ty)], children=children[uid]))
    assert len(rows) == 8
    dest = GENERATED / 'architecture-hunter-operational-sarcophagi.json'
    dest.write_text(json.dumps(dict(placements=rows, notes=[
        'Source-pixel overlaps compare opaque artwork in a top view. They do not establish attachment or height.',
        'The tray cell follows the open sprite layer offset. Saved components and occupants are recorded before gameplay.',
    ]), indent=2) + '\n', encoding='utf-8')
    print(len(rows), 'sarcophagi;', sum(len(r['children']) for r in rows), 'saved children')


if __name__ == '__main__':
    main()
