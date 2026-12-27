"""Survey the painted beds, scanner housings and scanner controls on saved Hunter maps."""
from collections import Counter, defaultdict, deque
import json
import math

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources


STATES = {'abed', 'bed', 'body_scanner_open', 'sleeperconsole', 'autodoc_open', 'sleeper_open'}


def painted_frames(row, appearance, layer, art):
    dx, dy = scene.finite_vector(appearance['sprite'].get('offset', '0,0'))
    x, y = row['position']
    width, height = layer['frameSize']
    origin = (32*(x+dx)-width/2, -32*(y+dy)-height/2)
    left, top = map(round, origin)
    assert math.dist(origin, (left, top)) < .01
    frames = []
    for index in range(len(layer['frameDelays'])):
        image = art.frame(layer['rsi'], layer['layer']['state'], layer['direction'], index)
        frames.append({(left+i%width, top+i//width):image.getpixel((i%width, i//width))
                       for i, alpha in enumerate(image.getchannel('A').tobytes()) if alpha})
    return frames


def overhang_profile(sheet, supported):
    # A fold follows connected cloth. Measure from its nearest supported pixel
    # through the actual silhouette, including around any holes in the paint.
    distances = dict.fromkeys(supported, 0)
    rim = Counter()
    queue = deque(sorted(supported))
    directions = {'west':(-1,0), 'east':(1,0), 'north':(0,-1), 'south':(0,1)}
    while queue:
        x,y = queue.popleft()
        for side,(dx,dy) in directions.items():
            neighbor = x+dx,y+dy
            if (x,y) in supported and neighbor in sheet and neighbor not in supported:
                rim[side] += 1
            if neighbor in sheet and neighbor not in distances:
                distances[neighbor] = distances[x,y]+1
                queue.append(neighbor)
    return dict(edgeContacts=dict(rim), pixelsByDistance=dict(sorted(Counter(distances.values()).items())),
                disconnectedSheetPixels=len(sheet)-len(distances))


def main():
    catalog = {r['id']: r for r in json.loads((GENERATED/'all-maps/inventory.json').read_bytes())['prototypes']}
    queue = json.loads((GENERATED/'architecture-ship-assembly-queue.json').read_bytes())
    targets = defaultdict(dict)
    for rows in queue['placements'].values():
        for path, uid, ref in rows:
            sprite = catalog[ref].get('sprite') or {}
            if (sprite.get('sprite', '').endswith('/yautja_machines.rsi') and
                    any(layer.get('state') in STATES for layer in sprite.get('layers', []))):
                targets[path][uid] = ref
    art = Sources()
    appearances = {}
    placements = []
    linens = []
    for path, owners in sorted(targets.items()):
        _, records = scene.read_map(bm.ROOT/path)
        transforms = scene.WorldTransforms(records)
        locations = defaultdict(list)
        hidden = scene.hidden_container_entities(records)
        for uid, record in records.items():
            parent = transforms.local(uid).get('parent')
            if parent and uid not in hidden:
                x, y, *_ = transforms.resolve(uid)
                locations[parent].append((x, y, uid, record['prototype']))
        for uid, ref in sorted(owners.items()):
            record = records[uid]
            assert ref == record['prototype']
            sprite = {**catalog[ref]['sprite'], **record['components'].get('Sprite', {})}
            if ref not in appearances:
                layers = []
                for layer in sprite['layers']:
                    rsi = layer.get('sprite', sprite['sprite'])
                    state = layer.get('state')
                    evidence = dict(layer=layer)
                    if state:
                        art.frame(rsi, state)
                        entry = next(s for s in art.metadata[rsi]['states'] if s['name'] == state)
                        directions = entry.get('directions', 1)
                        direction = 0 if directions == 1 else ['South','North','East','West'].index(sprite['overrideDir'])
                        image = art.frame(rsi, state, direction)
                        evidence.update(rsi=rsi, direction=direction, frameSize=image.size,
                                        firstFrameBounds=image.getchannel('A').getbbox(),
                                        frameDelays=entry.get('delays', [[1]] * directions)[direction])
                    layers.append(evidence)
                appearances[ref] = dict(sprite=sprite, layers=layers)
            assert sprite == appearances[ref]['sprite']
            x, y, yaw, _ = transforms.resolve(uid)
            parent = transforms.local(uid).get('parent')
            neighbors = [dict(uid=peer, prototype=source, delta=[px-x, py-y])
                         for px, py, peer, source in locations[parent]
                         if peer != uid and abs(px-x) <= 1 and abs(py-y) <= 1]
            placements.append(dict(path=path, uid=uid, prototype=ref, grid=parent, position=[x,y],
                                   yaw=yaw, neighbors=neighbors, savedComponents=record['components']))
            if 'CMBed' not in catalog[ref].get('ancestors', ()):
                continue
            bed = painted_frames(placements[-1], appearances[ref], appearances[ref]['layers'][0], art)[0]
            for peer in neighbors:
                info = catalog.get(peer['prototype'], {}).get('sprite') or {}
                cloth = {**info, **records[peer['uid']]['components'].get('Sprite', {})}
                if not cloth.get('sprite', '').endswith('/bedsheets.rsi'):
                    continue
                layer, = cloth['layers']
                state = layer.get('state', cloth.get('state'))
                image = art.frame(cloth['sprite'], state)
                dx,dy = peer['delta']
                piece, = painted_frames({'position':[x+dx,y+dy]}, {'sprite':cloth},
                    dict(frameSize=image.size, frameDelays=[1], rsi=cloth['sprite'], direction=0,
                         layer={'state':state}), art)
                shared = bed.keys() & piece.keys()
                if shared:
                    linens.append(dict(path=path, bed=uid, sheet=peer['uid'], prototype=peer['prototype'],
                        sheetSprite=cloth, bedPaintedPixels=len(bed), sheetPaintedPixels=len(piece),
                        sharedPaintedPixels=len(shared), sheetPixelsOutsideBed=len(piece)-len(shared),
                        overhang=overhang_profile(piece,shared)))
    pairs = []
    for row in placements:
        source = row['prototype']
        pod = next((part for part in ('CMUAutodoc', 'CMUBodyScanner') if part+'Console' in source), None)
        if pod is None:
            continue
        candidates = [peer for peer in row['neighbors'] if pod+'Pod' in peer['prototype']]
        pair = dict(path=row['path'], console=row['uid'], adjacentPods=candidates, layerChecks=[])
        console = appearances[source]
        controls = painted_frames(row, console, console['layers'][0], art)
        for peer in candidates:
            housing = next(r for r in placements if (r['path'], r['uid']) == (row['path'], peer['uid']))
            appearance = appearances[housing['prototype']]
            for layer in appearance['layers']:
                frames = painted_frames(housing, appearance, layer, art)
                overlap = []
                touches = []
                different = []
                shift = 1 if peer['delta'][0] > 0 else -1
                for control in controls:
                    next_column = {(x+shift, y) for x, y in control} - control.keys()
                    for body in frames:
                        shared = control.keys() & body.keys()
                        overlap.append(len(shared))
                        different.append(sum(control[xy] != body[xy] for xy in shared))
                        touches.append(len(next_column & body.keys()))
                pair['layerChecks'].append(dict(pod=peer['uid'], state=layer['layer']['state'],
                    framePairs=len(overlap), sharedPaintedPixels=[min(overlap),max(overlap)],
                    sharedPixelsWithDifferentPaint=[min(different),max(different)],
                    horizontalAdjacentPixels=[min(touches),max(touches)]))
        pairs.append(pair)
    result = dict(appearances=appearances, placements=placements, consoleNeighborhoods=pairs, bedLinen=linens,
                  note='Positions and layers are saved observations. An adjacent pivot alone does not prove that two objects share a physical support.')
    (GENERATED/'architecture-hunter-medical-assemblies.json').write_text(json.dumps(result, indent=2)+'\n')
    print(Counter(r['prototype'] for r in placements))


if __name__ == '__main__':
    main()
