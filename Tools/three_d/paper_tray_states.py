"""Resolve the stock Bin and ItemMapper layers for saved CM paper trays."""
from sprite_states import resolve_scene_pose


def resolve(item, model, defaults, record, records, prototypes, normalize_tint):
    saved = record['components']
    mapper = defaults.get('ItemMapper', {})
    sprite = defaults.get('Sprite', {})
    rule = {'whitelist': {'tags': ['Document', 'Write']}}
    owner = {**defaults.get('Bin', {}), **saved.get('Bin', {})}
    sprite_override = saved.get('Sprite', {})
    containers = saved.get('ContainerContainer', {}).get('containers', {})
    container = containers.get('bin-container', {})
    valid = (item.get('matchKind') == 'exact' and item['prototype'] in model['sourcePrototypes']
             and not record.get('missingComponents') and 'Bin' in defaults and 'ItemMapper' in defaults
             and sprite.get('state') == 'paper_bin0' and not sprite.get('layers') and not sprite.get('texture')
             and mapper.get('mapLayers') == {'paper_bin1': rule} and mapper.get('sprite') == model['referenceRsi']
             and mapper.get('containerWhitelist') is None and not mapper.get('spriteLayers')
             and 'ItemMapper' not in saved and 'Appearance' not in saved
             and set(sprite_override) <= {'type', 'offset'} and 'bin-container' == owner.get('containerId', 'bin-container')
             and isinstance(container, dict) and set(containers) <= {'bin-container'})
    members = container.get('ents', []) if isinstance(container, dict) else []
    valid = valid and isinstance(members, list) and all(type(u) is int and u in records for u in members)
    filled = False
    if valid:
        initial = [] if record.get('postMapInit') else owner.get('initialContents', [])
        valid = (isinstance(initial, list) and all(proto == 'CMPaper' for proto in initial)
                 and set(saved.get('Bin', {})) <= {'type', 'items', 'initialContents'})
        filled = bool(initial)
        for uid in members:
            child = records[uid]
            tags = {**prototypes.get(child['prototype'], {}).get('Tag', {}),
                    **child['components'].get('Tag', {})}.get('tags')
            if child['prototype'] == 'CMPaper' and tags is None:
                tags = ['Document']
            if 'Tag' in child.get('missingComponents', []):
                tags = []
            if tags is None and child['prototype'] not in prototypes:
                valid = False
            filled |= bool({'Document', 'Write'}.intersection(tags or []))
    if not valid:
        item.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                    unsupportedState='Paper tray requires its stock ItemMapper and known bin contents')
        return False
    if 'offset' in sprite_override:
        item['initializedSpriteOffset'] = [0, 0]
    # The connected client receives the prototype sprite at its ordinary pivot.
    state = 'paper_bin1' if filled else 'paper_bin0'
    return resolve_scene_pose(item, model, defaults, {**saved, 'Sprite': {'state': state}}, normalize_tint)
