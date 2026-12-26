"""Physical presentation of logical map levels and the game's sticky stair curves.

Logical depth is retained separately from physical Z. Three tiles provides the
clearance required by the existing 2.8-tile walls; the 2D sprite offset is not a
storey height. Keep this projection aligned with CMU3DZProjection.cs.
"""
from copy import deepcopy
import math

STORY_HEIGHT = 3.0


def curve_height(curve, t):
    t = max(0, min(1, t)) * (len(curve) - 1)
    i = min(int(t), len(curve) - 1)
    return curve[i] + (curve[min(i + 1, len(curve) - 1)] - curve[i]) * (t - i)


def stair_parts(curve, yaw, corner=False, lower=0, upper=0):
    # Source physics uses cardinal world rotation with tile-local coordinates.
    direction = round(yaw / (math.pi / 2)) % 4
    nx, ny = (12, 12) if corner else (12, 1) if direction % 2 else (1, 12)
    result = []
    for y in range(ny):
        for x in range(nx):
            u, v = (x + .5) / nx, (y + .5) / ny
            t = (1-v, u, v, 1-u)[direction] if not corner else (
                (2-u-v)/2, (u+1-v)/2, (u+v)/2, (1-u+v)/2)[direction]
            half_span = .5/nx if corner else .5/max(nx, ny)
            phase = max(curve_height(curve, t-half_span), curve_height(curve, t), curve_height(curve, t+half_span))
            height = STORY_HEIGHT * phase + lower + min(1, max(0, phase)) * (upper-lower)
            result.append({'min': [x/nx-.5, y/ny-.5, min(lower, height)],
                           'max': [(x+1)/nx-.5, (y+1)/ny-.5, height],
                           'color': '#69716F'})
    return result


def stack_scenes(scenes, default_level=0, *, consume=False):
    """Combine decks, optionally taking ownership of the source records for large CLI exports."""
    scenes = sorted(scenes, key=lambda s: s['map']['level'])
    if not scenes:
        raise ValueError('A stack needs at least one map')
    result = {'schemaVersion': 2, 'modelsUrl': scenes[0].get('modelsUrl', '../generated/models.json'),
              'coordinates': {**scenes[0].get('coordinates', {}), 'z': 'physical height in game tiles',
                              'level': 'logical map index', 'storyHeight': STORY_HEIGHT},
              'instances': [], 'tiles': [], 'tilePalette': {}, 'geometryVariants': {}, 'sourceReferences': {},
              'diagnostics': {'levels': {}}}
    levels = []
    for original in scenes:
        scene = original if consume else deepcopy(original)
        level = scene['map']['level']
        level_info = {'z': level, 'height': level * STORY_HEIGHT,
                      'label': 'Ground level' if level == 0 else f'Level {level:+d}'}
        if path := scene['map'].get('path'):
            level_info['path'] = path
        for entry in scene['map'].get('levels', []):
            if entry['z'] == level and 'roundStartStorage' in entry:
                level_info['roundStartStorage'] = entry['roundStartStorage']
        levels.append(level_info)
        prefix = f'{level}:'
        for entity in scene['instances']:
            entity['level'] = level
            entity['sceneKey'] = prefix + str(entity['id'])
            entity['position'][2] = level * STORY_HEIGHT
            if 'geometryKey' in entity:
                if entity.get('zStair') and entity['geometryKey'] == f"z-stair:{entity['id']}":
                    # The upper landing becomes available when its deck is stacked.
                    scene['geometryVariants'].pop(entity['geometryKey'], None)
                entity['geometryKey'] = prefix + entity['geometryKey']
        for tile in scene['tiles']:
            tile['level'] = level
            tile['z'] = level * STORY_HEIGHT
            tile['grid'] = prefix + str(tile['grid'])
            tile['palette'] = prefix + str(tile['palette'])
            # A floor is visible from the level below, including its underside.
            tile['solid'] = True
        for name in ('tilePalette', 'geometryVariants'):
            result[name].update({prefix + str(k): v for k, v in scene.get(name, {}).items()})
        result['sourceReferences'].update(scene.get('sourceReferences', {}))
        result.setdefault('sourceDecals',{}).update(scene.get('sourceDecals',{}))
        result['instances'].extend(scene['instances'])
        result['tiles'].extend(scene['tiles'])
        result['diagnostics']['levels'][str(level)] = scene.get('diagnostics', {})
    primary = next((s for s in scenes if s['map']['level'] == default_level), scenes[0])
    bounds = [min(s['map']['bounds'][i] for s in scenes) if i < 2 else
              max(s['map']['bounds'][i] for s in scenes) for i in range(4)]
    result['map'] = {**primary['map'], 'levels': levels, 'bounds': bounds,
                     'defaultLevel': primary['map']['level'], 'storyHeight': STORY_HEIGHT}
    project_stairs(result)
    return result


def project_stairs(result):
    """Fit native stair geometry to the available landing heights on one or more decks."""
    default_level = result['map']['level']
    stairs = [entity for entity in result['instances'] if entity.get('zStair')]
    landings = {(entity.get('level', default_level) + delta, math.floor(entity['position'][0]), math.floor(entity['position'][1]))
                for entity in stairs for delta in (0, 1)}
    floors = {}
    if landings:
        for tile in result['tiles']:
            key = tile.get('level', default_level), math.floor(tile['x']+.001), math.floor(tile['y']+.001)
            if key in landings:
                floors[key] = tile.get('elevation', 0)
    stair_count = 0
    for entity in stairs:
        stair = entity['zStair']
        level = entity.get('level', default_level)
        x, y = map(math.floor, entity['position'][:2])
        lower = floors.get((level, x, y), 0)
        upper = floors.get((level+1, x, y), 0)
        key = f"z-stair:{entity.get('sceneKey', entity['id'])}"
        result['geometryVariants'][key] = stair_parts(stair['heightCurve'], entity.get('yaw', 0),
                                                      stair.get('corner', False), lower, upper)
        if (ramp := entity.get('elevationRamp')) and ramp.get('physicsCurve'):
            dx, dy = ramp['direction']
            result['geometryVariants'][key] = stair_parts([ramp['top']/STORY_HEIGHT, ramp['bottom']/STORY_HEIGHT],
                                                         math.atan2(-dx, dy))
        from stair_materials import paint_stair
        paint_stair(entity, result['geometryVariants'][key])
        entity.update(geometryKey=key, renderYaw=stair.get('gridYaw', 0), renderOffset=[0, 0, 0],
                      modelId='CMU3DTopologyStairsFlightStudyCloud', matchKind='exact')
        entity.pop('unsupportedState', None)
        stair_count += 1
    result['diagnostics']['multiZStairs'] = stair_count
