"""CMU14. Resolve the visible layers of the modular supplies from the stock visualizers."""
import json
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageChops

RSI = '_RMC14/Objects/Weapons/Guns/Ammunition/Boxes/modular_boxes.rsi'
FILL = 'enum.CMItemSlotsLayers.Fill'
BULLET = 'enum.BulletBoxLayers.Fill'
DEPLOY = 'enum.DeployableItemVisuals.Deployed'
LEVELS = ('Empty', 'Low', 'Medium', 'High', 'Full')


def layers_for(defaults, opened, level):
    # CMStorageVisualizer changes only the empty layer on the six small shell boxes.
    # GenericVisualizer updates state and visibility independently on slot and bullet boxes.
    flags = defaults.get('GenericVisualizer', {}).get('visuals', {})
    result = []
    for layer in defaults['Sprite']['layers']:
        props = dict(layer)
        for key in layer.get('map', ()):
            if 'CMStorageVisualizer' in defaults and key == 'empty':
                props['visible'] = level == 'Empty'
            for channel in (FILL, BULLET, DEPLOY):
                choice = str(opened).lower() if channel == DEPLOY else level
                props.update(flags.get(channel, {}).get(key, {}).get(choice, {}))
        if props.get('visible', True):
            result.append((props['state'], props.get('color', '#FFFFFF').upper()))
    return tuple(result)


def appearances(defaults):
    if 'CMStorageVisualizer' in defaults:
        return {(True, level): layers_for(defaults, True, level) for level in ('Empty', 'Full')}
    openings = (False, True) if 'CMItemSlots' in defaults else (True,)
    return {(opened, level): layers_for(defaults, opened, level)
            for opened in openings for level in LEVELS}


@lru_cache(maxsize=256)
def layer_image(folder, name, color):
    sheet = Image.open(folder / (name + '.png')).convert('RGBA')
    if sheet.size != (32, 32):
        raise ValueError(name)
    return ImageChops.multiply(sheet, Image.new('RGBA', sheet.size, color))


def compose(folder, layers):
    result = Image.new('RGBA', (32, 32))
    for name, color in layers:
        result.alpha_composite(layer_image(folder, name, color))
    return result


def pose_key(defaults, opened, level):
    if 'CMStorageVisualizer' in defaults:
        return 'smallshell_empty' if level == 'Empty' else 'smallshell_box'
    layers = layers_for(defaults, opened, level)
    if not opened:
        return next(name for name, _ in layers if 'lid' in name)
    if level == 'Empty':
        return layers[0][0]
    return next(name for name, _ in layers if 'ammo' in name)


def saved_supply(model, defaults, saved):
    from modular_supply_data import SOURCES
    source = model.get('referencePrototype')
    failure = (None, 'Modular supply requires the original lid, contents and layer colors')
    if (source not in SOURCES or model['id'] != 'CMU3DMapModular' + source or
            model['referenceRsi'] != RSI or set(saved) - {'Transform'}):
        return failure
    expected, reference, layers = SOURCES[source]
    if inputs(defaults) != expected or set(layers) != set(model['spriteStates']):
        return failure
    return reference, None


def inputs(defaults):
    # Use the complete stock visualizer and starting contents, including inherited slots.
    import hashlib
    relevant = ('Sprite', 'GenericVisualizer', 'Appearance', 'CMItemSlots', 'ItemSlots',
                'DeployableItem', 'BulletBox', 'CMStorageVisualizer', 'StorageFill', 'Storage',
                'RandomSprite', 'ItemMapper', 'CMHolster', 'ContainerContainer')
    payload = {k: defaults[k] for k in relevant if k in defaults}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def reference_image(model, folder, state):
    from modular_supply_data import SOURCES
    layers = SOURCES[model['referencePrototype']][2][state]
    return compose(folder, layers)
