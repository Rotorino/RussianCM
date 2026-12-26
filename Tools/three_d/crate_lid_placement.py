"""Place source-foreground loose items on a closed crate's resolved lid."""
import math
from collections import defaultdict

from build_models import part_bounds
from placement import part_surface, vector
from wooden_cabinet_states import CRATES


def fit_medical_crates(instances, library, variants, records):
    # Shift every part before either the open well or the closed lid becomes
    # a support. These contacts use the same tile and parent, never a map UID.
    crates = [e for e in instances if e.get('modelId') in ('CMU3DMapStorageCrateMedical','CMU3DMapStorageCrateSecureWeYa') and e.get('matchKind')=='exact']
    if not crates:
        return

    def cell(e):
        return records[e['id']]['components']['Transform'].get('parent'), *e['position']

    peers = defaultdict(set)
    mini = defaultdict(list)
    for e in instances:
        if e.get('modelId') in ('CMU3DMapRMCRadiatorRedWest','CMU3DPrisonCatwalk') and e.get('matchKind')=='exact':
            peers[cell(e)].add(e['modelId'])
        if (e.get('modelId')=='CMU3DMapRMCCrateMini' and e.get('matchKind')=='exact' and
                abs(e.get('renderYaw',e.get('yaw',0))) < .0001):
            parent,x,y,z = cell(e)
            mini[parent,z].append((x,y))
    for crate in crates:
        same = peers[cell(crate)]
        # Radiator inside edge x=.28125, crate right side x=.4375.
        dx = -.15825 if 'CMU3DMapRMCRadiatorRedWest' in same else 0
        dz = .037 if 'CMU3DPrisonCatwalk' in same else 0
        if crate['modelId']=='CMU3DMapStorageCrateSecureWeYa':
            dx = 0
            parent,x,y,z = cell(crate)
            for mx,my in mini[parent,z]:
                # The west neighbor's right edge is +.25 and the crate's
                # left edge is -.4375. Keep the shifted shell inside its tile.
                shift = mx-x+.25+.4375+.002
                if 0 < shift <= .0625 and -.265 < my-y < .671:
                    dx = max(dx,shift)
        if not (dx or dz):
            continue
        move_crate(crate, library, variants, dx, dz)


def fit_steel_crates(instances, library, variants, records):
    # The sill and pan fit between the belt rails. The raised V joints
    # reach 0.15 tiles, while the side rails start at x=+/-0.44.
    def cell(e):
        return records[e['id']]['components']['Transform'].get('parent'), *e['position']
    belts = {cell(e) for e in instances if e.get('modelId')=='CMU3DConveyorBelt' and e.get('matchKind')=='exact'}
    if not belts:
        return
    for e in instances:
        if (e.get('modelId')=='CMU3DMapStorageCrateGeneric' and e.get('matchKind')=='exact' and
                cell(e) in belts):
            move_crate(e, library, variants, 0, .152)


def move_crate(crate, library, variants, dx, dz):
    original = crate.get('geometryKey') or crate['modelId']
    parts = variants.get(original,library[crate['modelId']]['parts'])
    key = f'{original}:fit:{dx}:{dz}'
    if key not in variants:
        def moved(value):
            x,y,z = vector(value)
            return [x+dx,y,z+dz]
        variants[key] = [dict(p,min=moved(p['min']),max=moved(p['max'])) for p in parts]
    crate['geometryKey'] = key


def resolve(instances, library, variants, records, defaults):
    lids = defaultdict(list)

    def transform(entity):
        x, y, z = entity['position']
        ox, oy, oz = entity.get('renderOffset', (0, 0, 0))
        parent = records[entity['id']]['components'].get('Transform', {}).get('parent')
        return x + ox, y + oy, oz, (parent, z), entity.get('renderYaw', entity['yaw'])

    for entity in instances:
        if entity.get('modelId') not in CRATES or entity.get('matchKind') != 'exact' or entity.get('spriteState') not in ('closed','locked','unlocked'):
            continue
        stock = defaults.get(entity['prototype'], {}).get('Sprite', {})
        sprite = {**stock, **records[entity['id']]['components'].get('Sprite', {})}
        if sprite.get('drawdepth', 'Objects') != 'Objects':
            continue
        model = library[entity['modelId']]
        parts = variants.get(entity.get('geometryKey'), model['parts'])
        bounds = part_surface({'parts': parts}, 'Lid top')
        if bounds:
            x, y, z, grid, yaw = transform(entity)
            low, high = bounds
            radius = math.hypot(max(abs(low[0]), abs(high[0])), max(abs(low[1]), abs(high[1])))
            for cx in range(math.floor(x-radius), math.floor(x+radius)+1):
                for cy in range(math.floor(y-radius), math.floor(y+radius)+1):
                    lids[grid, cx, cy].append((entity['id'], x, y, z, yaw, low, high))
    if not lids:
        return 0
    count = 0
    radii = {}
    for entity in instances:
        model = library.get(entity.get('modelId'))
        if not model or entity['id'] not in records:
            continue
        components = defaults.get(entity['prototype'], {})
        saved = records[entity['id']]['components']
        sprite = {**components.get('Sprite', {}), **saved.get('Sprite', {})}
        if 'Item' not in components or sprite.get('drawdepth') not in ('Items', 'SmallObjects'):
            continue
        x, y, height, grid, yaw = transform(entity)
        parts = variants.get(entity.get('geometryKey'), model['parts'])
        key = entity.get('geometryKey') or model['id']
        if not parts:
            continue
        if key not in radii:
            radii[key] = max(math.hypot(max(abs(a[0]), abs(b[0])), max(abs(a[1]), abs(b[1])))
                             for a, b in map(part_bounds, parts))
        radius = radii[key]
        nearby = {lid[0]:lid for cx in range(math.floor(x-radius), math.floor(x+radius)+1)
                  for cy in range(math.floor(y-radius), math.floor(y+radius)+1)
                  for lid in lids.get((grid,cx,cy), ())}
        bottom = None
        selected = None
        for uid, sx, sy, sz, angle, low, high in nearby.values():
            c, s = math.cos(angle), math.sin(angle)
            u = c*(x-sx) + s*(y-sy) - (low[0]+high[0])/2
            v = -s*(x-sx) + c*(y-sy) - (low[1]+high[1])/2
            hx, hy = (high[0]-low[0])/2, (high[1]-low[1])/2
            if any(overlap(p, u, v, yaw-angle, hx, hy) for p in parts):
                if bottom is None:
                    bottom = min(part_bounds(p)[0][2] for p in parts)
                lift = sz + high[2] - bottom + .002
                if lift > height and (selected is None or (lift, -uid) > selected[:2]):
                    selected = lift, -uid, sz + high[2]
        if selected:
            lift, negative_uid, top = selected
            entity['renderOffset'] = [*entity.get('renderOffset', (0, 0))[:2], round(lift, 6)]
            entity['support'] = dict(entity=-negative_uid, height=top, method='closed crate lid')
            count += 1
    return count


# CMU14 - an optional tolerance excludes shared edges in tightly packed displays.
def overlap(part, u, v, angle, hx, hy, edge_tolerance=0.):
    low, high = vector(part['min']), vector(part['max'])
    cx, cy = (low[0]+high[0])/2, (low[1]+high[1])/2
    c, s = math.cos(angle), math.sin(angle)
    dx, dy = u+c*cx-s*cy, v+s*cx+c*cy
    pitch = math.radians(part.get('pitch', 0))
    w = ((high[0]-low[0])*abs(math.cos(pitch)) + (high[2]-low[2])*abs(math.sin(pitch)))/2
    h = (high[1]-low[1])/2
    angle += math.radians(part.get('yaw', 0))
    c, s = math.cos(angle), math.sin(angle)
    return (abs(dx) + edge_tolerance < hx+w*abs(c)+h*abs(s) and abs(dy) + edge_tolerance < hy+w*abs(s)+h*abs(c)
            and abs(c*dx+s*dy) + edge_tolerance < w+hx*abs(c)+hy*abs(s) and abs(-s*dx+c*dy) + edge_tolerance < h+hx*abs(s)+hy*abs(c))
