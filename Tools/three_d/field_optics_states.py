"""Resolve the dropped binocular layer set by ItemCamouflageVisualizerSystem."""
from collections import defaultdict

from inventory import component_map
from sprite_states import resolve_scene_pose

MODELS = {'CMU3DMapFieldBinoculars', 'CMU3DUtilityRMCBinocularsCivCloud', 'CMU3DMapFieldMonocular'}
PROTOTYPES = {'RMCBinoculars', 'RMCBinocularsPVE', 'RMCBinocularsCiv', 'RMCBinocularsCivPVE'}


def planet_camouflages(kinds, resolver):
    """Index configured planet decks. Standalone loads use the round system's Jungle default."""
    by_path = defaultdict(set)
    for prototype in kinds['entity'].values():
        if 'RMCPlanetMapPrototype' not in component_map(prototype):
            continue
        planet = component_map(resolver.resolve(prototype['id']))['RMCPlanetMapPrototype']
        game_map = kinds['gameMap'].get(planet.get('mapId'))
        if game_map:
            for path in [game_map['mapPath'], *game_map.get('mapsAbove', []), *game_map.get('mapsBelow', [])]:
                by_path[path].add(planet.get('camouflage', 'Jungle'))
    return {path: next(iter(values)) if len(values) == 1 else None for path, values in by_path.items()}


def resolve(instance, model, defaults, record, camouflage, normalize_tint):
    saved = record['components']
    owner = {**defaults.get('ItemCamouflage', {}), **saved.get('ItemCamouflage', {})}
    if 'ItemCamouflage' in record.get('missingComponents', ()):
        owner = {}
    states = owner.get('states') or {}
    state = states.get(camouflage) if isinstance(states, dict) else None
    if (instance.get('matchKind') != 'exact' or not isinstance(states, dict) or
            any(owner.get(k) for k in ('layers', 'colors', 'camouflageVariations')) or
            states and camouflage is None or state is not None and state not in model['spriteStates']):
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Field optics require a known ground sprite and camouflage')
        return False
    if not resolve_scene_pose(instance, model, defaults, saved, normalize_tint):
        return False
    if state is not None:
        instance.update(spriteState=state, referenceState=state)
    return True


def resolve_gas_mask(instance, model, defaults, record, camouflage, normalize_tint, library):
    saved = record['components']
    sprite = defaults.get('Sprite', {})
    owner = {**defaults.get('ItemCamouflage', {}), **saved.get('ItemCamouflage', {})}
    layers = [{'state':'base'}, {'state':'camo', 'map':['enum.ItemCamouflageLayers.Layer']}]
    colors = owner.get('colors')
    available = (instance.get('matchKind') == 'exact' and instance['prototype'] == 'CMMaskGas'
                 and sprite.get('layers') == layers and isinstance(colors, dict) and camouflage is not None
                 and not any(owner.get(k) for k in ('states','layers','camouflageVariations'))
                 and not record.get('missingComponents') and not saved.get('Sprite')
                 and not saved.get('Appearance', {}).get('data'))
    try:
        color = normalize_tint(colors.get(camouflage, '#FFFFFF')) if available else None
    except ValueError:
        color = None
    pose = None
    if color:
        pose = model if color == '#FFFFFF' else library.get(model['id'] + color[1:])
    if pose is None or pose.get('referenceRsi') != model['referenceRsi']:
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Gas mask requires its original base, camouflage layer and known color')
        return False
    if not resolve_scene_pose(instance, model, defaults, {**saved, 'Sprite': {'layers': [layers[0]]}}, normalize_tint):
        return False
    instance.update(modelId=pose['id'], candidateModelIds=[pose['id']])
    return True
