"""CMU14: apply authored grid-local heights without changing saved or logical-Z coordinates."""
from __future__ import annotations

import math
from pathlib import Path

from inventory import load_yaml

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'Content.CMU/Resources/Prototypes/CMU14/ThreeD/Elevation'


def vector(value):
    return tuple(float(v) for v in (value.split(',') if isinstance(value, str) else value))


class Field:
    def __init__(self, profile):
        self.heights = {}
        self.ramps = {}
        self.source_treads = {}
        self.suppressed = {(tuple(map(int, vector(tile))), prototype) for prototype, tiles in profile.get('suppressedStairs', {}).items() for tile in tiles}
        self.openings = {tuple(map(int, vector(tile))) for tile in profile.get('stairOpenings', [])}
        for region in profile.get('regions', []):
            x0, y0, x1, y1 = vector(region['bounds'])
            h = float(region['height'])
            if (not all(math.isfinite(v) for v in (x0, y0, x1, y1, h)) or
                    any(v != int(v) for v in (x0, y0, x1, y1)) or abs(h) > 16 or
                    x1 <= x0 or y1 <= y0 or (x1-x0)*(y1-y0) > 100000):
                raise ValueError('Elevation requires bounded, integer tile rectangles and finite heights')
            for y in range(int(y0), int(y1)):
                for x in range(int(x0), int(x1)):
                    if (x, y) in self.heights:
                        raise ValueError('Overlapping elevation rectangles')
                    self.heights[x, y] = h
        for ramp in profile.get('ramps', []):
            tile = tuple(int(v) for v in vector(ramp['tile']))
            direction = vector(ramp['direction'])
            treads = ramp.get('treads', [])
            diagonal = bool(treads) and tuple(map(abs, direction)) == (1, 1)
            if (tile in self.ramps or (direction not in ((1, 0), (-1, 0), (0, 1), (0, -1)) and not diagonal) or
                    not all(math.isfinite(ramp[k]) for k in ('bottom', 'top')) or
                    not 0 < ramp['top']-ramp['bottom'] <= 4):
                raise ValueError('Elevation ramps require unique tiles and a finite cardinal rise')
            strips = [vector(s) for s in ramp.get('landingStrips', [])]
            self.ramps[tile] = {**ramp, 'direction': direction, 'landingStrips': strips} if strips else {**ramp, 'direction': direction}
            if treads:
                yaw = math.radians(ramp.get('treadYaw', 0))
                boxes = [(vector(t['bounds']), t['height']) for t in treads]
                if (not ramp.get('sourcePrototype') or not math.isfinite(yaw) or
                        not 0 < ramp.get('treadScale', 1) < math.inf or
                        any(not (-.5 <= a < c <= .5 and -.5 <= b < d <= .5 and
                                 0 < h <= ramp['top']-ramp['bottom']+.00001) for (a,b,c,d),h in boxes) or
                        any(not (0 <= a < c <= 1 and 0 <= b < d <= 1) for a,b,c,d in strips)):
                    raise ValueError('Invalid source stair footprint')
                pose = tile, math.cos(yaw), math.sin(yaw), boxes, ramp['bottom']
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        self.source_treads.setdefault((tile[0]+dx, tile[1]+dy), []).append(pose)

    def floor(self, tile):
        return self.heights.get(tuple(tile), 0)

    def height(self, x, y):
        tile = math.floor(x), math.floor(y)
        ramp = self.ramps.get(tile)
        if not ramp or ramp.get('treads'):
            height = self.floor(tile)
            if ramp and any(a <= x-tile[0] <= c and b <= y-tile[1] <= d
                            for a,b,c,d in ramp.get('landingStrips', [])):
                return ramp['top']
            for (tx,ty),c,s,boxes,bottom in self.source_treads.get(tile, []):
                dx,dy = x-tx-.5, y-ty-.5
                u,v = c*dx+s*dy, -s*dx+c*dy
                for (x0,y0,x1,y1),h in boxes:
                    if x0 <= u <= x1 and y0 <= v <= y1:
                        height = max(height, bottom+h)
            return height
        dx, dy = ramp['direction']
        t = min(1, max(0, (x-tile[0]-.5)*dx + (y-tile[1]-.5)*dy + .5))
        return ramp['bottom'] + t * (ramp['top']-ramp['bottom'])


def load_profiles():
    return {p['id']: p for path in sorted(SOURCE.glob('*.yml'))
            for p in load_yaml(path.read_text(encoding='utf-8')) or [] if p.get('type') == 'cmu3DElevation'}


def apply_scene(instances, tiles, records, transforms, library, variants, profiles=None):
    profiles = load_profiles() if profiles is None else profiles
    fields = {}
    for uid, record in records.items():
        if 'CMU3DElevation' not in record['components']:
            continue
        name = record['components']['CMU3DElevation']['profile']
        fields[uid] = Field(profiles[name])
    if not fields:
        return {}

    def local(grid, x, y):
        gx, gy, yaw, _ = transforms.resolve(grid)
        c, s = math.cos(yaw), math.sin(yaw)
        return c*(x-gx)+s*(y-gy), -s*(x-gx)+c*(y-gy)

    raised_tiles = raised_entities = fitted_stairs = 0
    landing_tiles = []
    for tile in tiles:
        field = fields.get(tile['grid'])
        if field is None:
            continue
        x, y = local(tile['grid'], tile['x'], tile['y'])
        cell = round(x), round(y)
        height = field.floor(cell)
        if cell in field.openings:
            tile['floorFragments'] = []
        tile['elevation'] = height
        if (ramp := field.ramps.get(cell)) and not ramp.get('sourcePrototype'):
            tile['elevationRamp'] = ramp
        neighbors = [field.floor((cell[0]+dx, cell[1]+dy)) for dx, dy in ((0,-1),(1,0),(0,1),(-1,0))]
        tile['foundationDepth'] = round(height - min(height, *neighbors) + .07, 6)
        if ramp and ramp.get('landingStrips'):
            fragments = tile.get('floorFragments', [[0,0,1,1]])
            pieces = [(max(a,x), max(b,y), min(c,z), min(d,w))
                      for a,b,c,d in fragments for x,y,z,w in ramp['landingStrips']
                      if max(a,x) < min(c,z) and max(b,y) < min(d,w)]
            if pieces:
                landing_tiles.append({**tile, 'elevation': ramp['top'], 'floorFragments': pieces,
                                      'foundationDepth': ramp['top']-height})
        raised_tiles += height != 0
    tiles.extend(landing_tiles)

    hidden = []
    for entity in instances:
        parent = entity.get('decalGrid', entity['id'])
        seen = set()
        while parent not in fields and parent in records and parent not in seen:
            seen.add(parent)
            parent = transforms.local(parent).get('parent', 0)
        if parent not in fields:
            continue
        field = fields[parent]
        x, y = local(parent, *entity['position'][:2])
        ramp = field.ramps.get((math.floor(x), math.floor(y)))
        if ((math.floor(x), math.floor(y)), entity['prototype']) in field.suppressed:
            hidden.append(entity)
            continue
        model = library.get(entity.get('modelId'), {})
        height = field.height(x, y)
        if ramp and ramp.get('treads') and (entity['prototype'] == ramp['sourcePrototype'] or
                                             entity['prototype'] in ramp.get('baseTrim', [])):
            height = ramp['bottom']
        if ramp and (not ramp.get('treads') or ramp.get('treadScale', 1) != 1) and ramp.get('geometry', True) and ramp['sourcePrototype'] == entity['prototype'] and model.get('parts'):
            height = ramp['bottom']
            parts = variants.get(entity.get('geometryKey'), model['parts'])
            top = max(vector(p['max'])[2] for p in parts)
            scale = ramp.get('treadScale', 1) if ramp.get('treads') else (ramp['top']-ramp['bottom'])/top
            key = f"elevation:{parent}:{entity['id']}"
            variants[key] = [{**p, 'min': [*vector(p['min'])[:2], vector(p['min'])[2]*scale],
                             'max': [*vector(p['max'])[:2], vector(p['max'])[2]*scale]} for p in parts]
            entity['geometryKey'] = key
            entity['elevationRamp'] = ramp
            if not ramp.get('treads'):
                entity['renderYaw'] = transforms.resolve(parent)[2] + math.atan2(-ramp['direction'][0], ramp['direction'][1])
            fitted_stairs += 1
        if entity.get('zStair') and ramp and ramp.get('physicsCurve'):
            entity['elevationRamp'] = ramp
        offset = list(entity.get('renderOffset', [0, 0, 0]))
        offset[2] += height
        entity['renderOffset'] = offset
        entity['elevation'] = round(height, 6)
        raised_entities += height != 0
    hidden_ids = {id(e) for e in hidden}
    instances[:] = [e for e in instances if id(e) not in hidden_ids]
    return {'suppressedStairProjections': len(hidden), 'profiles': len(fields), 'elevatedTiles': raised_tiles, 'elevatedEntities': raised_entities,
            'fittedStairTiles': fitted_stairs}
