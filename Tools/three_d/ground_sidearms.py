"""CMU14 - stock ground sidearm layers and saved map startup appearance."""
from PIL import Image

SLIDE = 'enum.RMCMagazineVisuals.SlideOpen'


def composite(folder, state):
    # Use the actual layered Sprite. The inventory icon can differ from both
    # visible layers. mag-0 denotes the composite with the slide open.
    body = 'bolt-open' if state in ('bolt-open', 'mag-0') else 'base'
    with Image.open(folder / (body + '.png')) as source:
        image = source.convert('RGBA')
    if state in ('icon', 'mag-0'):
        with Image.open(folder / 'mag-0.png') as overlay:
            image.alpha_composite(overlay.convert('RGBA'))
    return image


def saved_sidearm(model, components, saved):
    failure = None, 'Sidearm requires stock layers and a known startup appearance'
    slide = 'bolt-open' in model['spriteStates']
    overlay = 'icon' in model['spriteStates']
    layers = [dict(state='base', map=[SLIDE if slide else 'enum.GunVisualLayers.Base'])]
    if overlay:
        layers.append(dict(state='mag-0', map=['enum.GunVisualLayers.Mag']))
    sprite = dict(type='Sprite', sprite=model['referenceRsi'], drawdepth='Items', layers=layers, noRot=False)
    if not overlay:
        sprite['state'] = 'icon'
    holder = components.get('AttachableHolder', {})
    if (components.get('Sprite') != sprite or 'Gun' not in components or 'Item' not in components or
            'RandomSprite' in components or 'randomAttachmentChance' in holder or
            any('random' in slot or 'startingAttachable' in slot for slot in holder.get('slots', {}).values() if slot) or
            set(saved) - {'Transform', 'ContainerContainer', 'RevolverAmmoProvider', 'RMCWeaponAccuracy', 'UseDelay'}):
        return failure
    # YAML resolves the unquoted visualizer keys as booleans. The JSON
    # inventory retains the same mapping with lowercase string keys.
    visual = components.get('GenericVisualizer')
    if slide:
        if not isinstance(visual, dict):
            return failure
        branches = visual.get('visuals')
        outer = branches.get(SLIDE) if isinstance(branches, dict) else None
        states = outer.get(SLIDE) if isinstance(outer, dict) else None
        if not isinstance(states, dict):
            return failure
        if all(type(key) is bool for key in states):
            opened, closed = True, False
        elif all(type(key) is str for key in states):
            opened, closed = 'true', 'false'
        else:
            return failure
        expected = {opened: {'state': 'bolt-open'}, closed: {'state': 'base'}}
        if visual != dict(type='GenericVisualizer', visuals={SLIDE: {SLIDE: expected}}):
            return failure
    elif visual is not None:
        return failure
    if slide != ('RMCMagazineVisuals' in components):
        return failure
    containers = saved.get('ContainerContainer', {}).get('containers', {})
    for key, value in containers.items():
        if (not isinstance(value, dict) or value.get('showEnts') or value.get('ent') or
                value.get('ents') and key != 'revolver-ammo'):
            return failure
    if overlay:
        mag = dict(type='MagazineVisuals', magState='mag', steps=1, zeroVisible=True)
        slot = components.get('ItemSlots', {}).get('slots', {}).get('gun_magazine')
        if (components.get('MagazineVisuals') != mag or not slot or 'MagazineAmmoProvider' not in components or
                'RevolverAmmoProvider' in saved or 'revolver-ammo' in containers):
            return failure
        if slot.get('startingItem'):
            return 'icon', None
        return ('bolt-open' if slide else 'base'), None
    source = components.get('RevolverAmmoProvider')
    if not source or not slide or 'MagazineVisuals' in components:
        return failure
    # SharedGunSystem.GetRevolverCount counts occupied slots, including
    # serialized entities in an otherwise empty prototype.
    provider = saved.get('RevolverAmmoProvider', {})
    occupied = [e for e in provider.get('ammoSlots', []) if e is not None]
    if (set(provider) - {'type', 'ammoSlots'} or
            occupied != containers.get('revolver-ammo', {}).get('ents', []) or
            any(type(e) is not int or e <= 0 for e in occupied)):
        return failure
    return ('base' if source.get('proto') or occupied else 'bolt-open'), None
