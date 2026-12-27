"""Locate the saved neighbors of Hunter monitors and terminals in the stage 55 queue."""
import argparse
from collections import Counter, defaultdict
import json
from math import floor

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED, HULL

SOURCE = 'CMU14/Yautja/Structures/yautja_machines.rsi'
STATES = {'smallmonitor', 'terminal'}
RUNTIME = {
    'Appearance', 'GenericVisualizer', 'ActivatableUI', 'UserInterface', 'PowerReceiver',
    'ApcPowerReceiver', 'Computer', 'DeviceNetwork', 'PointLight', 'EntityStorage',
}


def main(crew=False):
    queue = json.loads((GENERATED / 'architecture-ship-assembly-queue.json').read_bytes())
    inventory = json.loads((GENERATED / 'all-maps/inventory.json').read_bytes())
    catalog = {row['id']: row for row in inventory['prototypes']}
    groups = defaultdict(dict)
    candidates = [row for group in ('Ship-associated structure or fixture requiring family review','hunter-table-terminals',
                  'hunter-wall-screens','hunter-screen-groups','hunter-shuttle-desks','Hunter screen; furnished window fit open')
                  for row in queue['placements'].get(group,[])]
    if crew:
        candidates = [row for group in queue['placements'].values() for row in group
                      if row[2].startswith('CMUHunterShipPlacedComputerCrewMonitoring')]
    for path, uid, ref in candidates:
        sprite = catalog[ref].get('sprite') or {}
        layer = (sprite.get('layers') or [{}])[0]
        if crew or sprite.get('sprite') == SOURCE and layer.get('state') in STATES:
            groups[path][uid] = ref

    placements = []
    for path, targets in groups.items():
        _, records = scene.read_map(bm.ROOT / path)
        cells = defaultdict(list)
        for uid, record in records.items():
            transform = record['components'].get('Transform', {})
            if 'parent' in transform:
                x, y = scene.finite_vector(transform.get('pos', '0,0'))
                cells[transform['parent'], floor(x), floor(y)].append((uid, record['prototype']))

        for uid, ref in targets.items():
            record = records[uid]
            assert record['prototype'] == ref
            transform = record['components']['Transform']
            grid = transform['parent']
            x, y = scene.finite_vector(transform.get('pos', '0,0'))
            proto = catalog[ref]
            sprite = {**proto['sprite'], **record['components'].get('Sprite', {})}
            dx, dy = scene.finite_vector(sprite.get('offset', '0,0'))
            neighbors = {}
            for key, xx, yy in [('pivot', x, y), ('paintedCenter', x + dx, y + dy)]:
                neighbors[key] = [
                    dict(uid=i, prototype=k) for i, k in cells[grid, floor(xx), floor(yy)] if i != uid
                ]
            # A half-tile sprite offset can put the center directly on a hull face.
            cx, cy = x + dx, y + dy
            cols = [floor(cx) - 1, floor(cx)] if cx.is_integer() else [floor(cx)]
            rows = [floor(cy) - 1, floor(cy)] if cy.is_integer() else [floor(cy)]
            neighbors['boundaryHull'] = [
                dict(uid=i, prototype=k) for col in cols for row in rows
                if (col, row) != (floor(cx), floor(cy))
                for i, k in cells[grid, col, row] if k.startswith(HULL)
            ]
            nearby = [n['prototype'] for n in neighbors['paintedCenter']]
            if any(n.startswith(HULL) for n in nearby):
                context = 'Hull in painted-center cell'
            elif neighbors['boundaryHull']:
                context = 'Hull across painted-center boundary'
            elif 'CMUYautjaHunterShuttleConsoleBase' in nearby:
                context = 'Shuttle console base in painted-center cell'
            elif any(any(part in n for part in ('EngineRouter', 'CMSMES', 'EngineHeater', 'PowerTransformer')) for n in nearby):
                context = 'Power machinery in painted-center cell'
            elif any('1tileendtable' in n for n in nearby):
                context = 'Reinforced end table in painted-center cell'
            else:
                context = 'Other or empty painted-center cell'
            components = set(proto['components']) | set(record['components'])
            placements.append(dict(
                path=path, uid=uid, prototype=ref, position=[x, y], spriteOffset=[dx, dy],
                savedRotation=transform.get('rot', '0 rad'), savedGrid=grid,
                spriteDirectionOverride=sprite.get('overrideDir'), visibleLayers=sprite['layers'],
                runtimeComponents=sorted(components & RUNTIME), context=context, neighbors=neighbors,
            ))
            if crew:
                around = []
                for ix in range(floor(x+dx)-1,floor(x+dx)+2):
                    for iy in range(floor(y+dy)-1,floor(y+dy)+2):
                        for other,source in cells[grid,ix,iy]:
                            if other == uid:
                                continue
                            px,py = scene.finite_vector(records[other]['components']['Transform'].get('pos','0,0'))
                            around.append(dict(uid=other,prototype=source,delta=[px-x,py-y]))
                placements[-1].update(stockSprite=sprite,savedComponents=record['components'],paintedNeighborhood=around)

    assert len(placements) == len({(r['path'], r['uid']) for r in placements}) == sum(map(len, groups.values()))
    states = Counter(r['visibleLayers'][0]['state'] for r in placements)
    contexts = Counter(r['context'] for r in placements)
    result = dict(stockStates=states, contexts=contexts, placements=placements, notes=[
        'Pivot and painted-center cells are recorded separately. A shared cell does not establish physical contact.',
    ])
    filename = 'architecture-hunter-crew-monitors.json' if crew else 'architecture-hunter-console-ensembles.json'
    (GENERATED / filename).write_text(
        json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(dict(states), dict(contexts))


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--crew',action='store_true')
    main(parser.parse_args().crew)
