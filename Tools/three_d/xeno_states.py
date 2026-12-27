"""CMU14: source-owned, independently visible hive layers and portable state scenes."""
import json
import math


def validate(model, validate_model, resource_file):
    states = model['xenoStates']
    if not isinstance(states, dict) or not 1 <= len(states) <= 8:
        raise ValueError('Hive appearances require one to eight audited RSI sources')
    if any(model.get(k) for k in ('spriteStates', 'vehicleLayers', 'doorSpriteStates', 'cornerSurfaces', 'connectToNeighbours')):
        raise ValueError('Hive layers cannot combine with another geometry state owner')
    template = {k: v for k, v in model.items() if k not in ('xenoStates', 'xenoSpriteOffset')}
    checked = {}
    for rsi, definitions in states.items():
        folder = resource_file(rsi)
        metadata = {s['name']: s for s in json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))['states']}
        checked[rsi] = {}
        for state, definition in definitions.items():
            source = metadata[state]
            delays = source.get('delays', [[1]])[0]
            if source.get('directions', 1) not in (1, 4) or any(row != delays for row in source.get('delays', [delays])):
                raise ValueError(f'{rsi}/{state}: hive layers require consistent cardinal source frames')
            frames = definition['frames']
            if definition['delays'] != delays or len(frames) != len(delays) or len(frames) > 64:
                raise ValueError(f'{rsi}/{state}: source frame timing mismatch')
            if any(not math.isfinite(d) or d <= 0 for d in delays):
                raise ValueError('Invalid source frame duration')
            checked[rsi][state] = dict(delays=delays, frames=[dict(parts=validate_model({**template, 'parts': f['parts']})['parts'] if f['parts'] else []) for f in frames])
    return {**model, 'xenoStates': checked}


def model_document(model, build_document):
    parts = list(model['parts'])
    scenes = [dict(name='Default composition', nodes=list(range(len(parts))))]
    timings = {}
    for rsi, definitions in model['xenoStates'].items():
        for state, definition in definitions.items():
            name = rsi.rsplit('/', 1)[-1] + '/' + state
            timings[name] = definition['delays']
            for i, frame in enumerate(definition['frames']):
                start = len(parts)
                parts.extend(frame['parts'])
                scene = dict(name=f'{name}:{i}')
                if len(parts) > start:
                    scene['nodes'] = list(range(start, len(parts)))
                scenes.append(scene)
    document, binary = build_document({**model, 'parts': parts})
    document['scenes'] = scenes
    document['scene'] = 0
    document.setdefault('extras', {}).update(xenoLayerDelays=timings,
        statePlayback='Default scene is the composed object. Other scenes expose individual source-layer frames; native playback uses the existing RSI owner.')
    return document, binary


# CMU14 - the resin door stores all its appearances in one layered hive model.
RESIN_DOOR = 'CMU3DHiveDoorXenoResin'
RESIN_RSI = '/Textures/_RMC14/Structures/Xenos/xeno_resin_door.rsi'
RESIN_POSES = {'Open': 'resinopen', 'Opening': 'resinopening', 'Closing': 'resinclosing'}


def _resin_data(model, name):
    states = model.get('xenoStates', {}).get(RESIN_RSI, {})
    data = states.get(name, {})
    frames = data.get('frames', [])
    delays = data.get('delays', [])
    if (states.get('closed_unlit', {}).get('frames') != [{'parts': []}] or
            len(frames) != (1 if name == 'resinopen' else 7) or len(delays) != len(frames) or
            any(not f.get('parts') for f in frames) or
            any(not isinstance(d, (int, float)) or not 0 < d < float('inf') for d in delays)):
        return None
    return data


def resin_pose(entity, model, defaults, saved):
    """Select the initial RSI frame for a saved transition without changing its timer."""
    if (not isinstance(saved, dict) or not model or entity.get('modelId') != RESIN_DOOR or model.get('id') != RESIN_DOOR or model.get('referenceRsi') != RESIN_RSI or
            entity['prototype'] != 'DoorXenoResin' or entity.get('matchKind') != 'exact' or
            set(saved) - {'Door', 'Transform'}):
        return False
    sprite = defaults.get('Sprite')
    layers = [dict(state='resin' if key == 'Base' else 'closed_unlit',
                   map=['enum.DoorVisualLayers.' + key]) for key in ('Base', 'BaseUnlit', 'BaseBolted')]
    if sprite != dict(type='Sprite', sprite=RESIN_RSI.removeprefix('/Textures/'), layers=layers):
        return False
    override = saved.get('Door', {})
    if not isinstance(override, dict) or override.get('type') != 'Door' or set(override) - {'type', 'state', 'secondsUntilStateChange'}:
        return False
    door = defaults.get('Door', {})
    state = override.get('state')
    name = RESIN_POSES.get(state) if isinstance(state, str) else None
    if not name or door.get(state.lower() + 'SpriteState') != name:
        return False
    if not _resin_data(model, name):
        return False
    entity.update(doorState=state, referenceState=name, resinFrame=0)
    return True


def resin_key(name):
    return RESIN_DOOR + ':xeno:' + name + ':0'


def _matches_resin_key(entity, name):
    key = resin_key(name)
    # Stacked exports namespace both the geometry and its owner with the deck.
    if 'sceneKey' in entity:
        level, uid = entity.get('level'), entity.get('id')
        if type(level) is not int or type(uid) is not int or entity['sceneKey'] != f'{level}:{uid}':
            return False
        key = f'{level}:{key}'
    return entity.get('geometryKey') == key


def resin_source(entity, model):
    name = RESIN_POSES.get(entity.get('doorState'))
    if (name and entity.get('referenceState') == name and entity.get('resinFrame') == 0 and
            entity.get('prototype') == 'DoorXenoResin' and entity.get('matchKind') == 'exact' and
            entity.get('modelId') == RESIN_DOOR and model.get('id') == RESIN_DOOR and model.get('referenceRsi') == RESIN_RSI and
            _matches_resin_key(entity, name)):
        return _resin_data(model, name)
    return None
