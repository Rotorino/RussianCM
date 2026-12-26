"""Resolve only the proven empty base of the RMC utility attachment point."""
from charger_states import _containers

PROTOTYPE = 'RMCUtilityAttachmentPoint'
MOHAWK_MODULES = {'CMUMohawkInternalModulePort', 'CMUMohawkInternalModuleStarboard', 'CMUMohawkInternalModuleAft'}
RSI = '_RMC14/Structures/Machines/dropship_attachment_points.rsi'
STATE = 'equip_base'
ATTACHED = 'enum.DropshipPointVisualsLayers.AttachedUtility'
BASE = 'enum.DropshipPointVisualsLayers.AttachmentBase'
SLOT = 'rmc_dropship_utility_point_container_slot'
LAYERS = [{'state': STATE, 'map': [ATTACHED]}, {'state': STATE, 'map': [BASE]}]
EMPTY_APPEARANCE = {'enum.DropshipUtilityVisuals.Sprite': '', 'enum.DropshipUtilityVisuals.State': ''}


def resolve_hull(instance, model, defaults, saved):
    sprite=defaults.get('Sprite',{})
    layers=sprite.get('layers',[])
    try:
        occupied=any(_containers({**defaults.get('ContainerContainer',{}),**saved.get('ContainerContainer',{})}).values())
    except (TypeError,ValueError,AttributeError):
        occupied=True
    # CMU14 - empty dropship engine socket.
    if model['referencePrototype'] == 'RMCEngineAttachmentPoint':
        engine_layers = [{'state': 'fuel_base', 'map': [ATTACHED], 'rotation': 180, 'visible': False},
                         {'state': 'fuel_base', 'map': [BASE]}]
        if (instance.get('matchKind') == 'exact' and instance['prototype'] == model['referencePrototype']
                and model['referenceRsi'] == '_RMC14/Objects/dropship_attachments.rsi'
                and model['referenceState'] == 'fuel_base' and 'DropshipEnginePoint' in defaults
                and sprite == {'type': 'Sprite', 'sprite': model['referenceRsi'], 'layers': engine_layers}
                and not occupied and saved.keys() <= {'Transform', 'ContainerContainer'}):
            instance['hullMountPose'] = 'empty'
        else:
            instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                            unsupportedState='Changed engine socket requires the stock attachment visualizer')
        return
    if (instance.get('matchKind')=='exact' and instance['prototype']==model['referencePrototype'] and
            sprite.get('sprite')==model['referenceRsi'] and layers and layers[0]=={'state':model['referenceState']} and
            not saved.get('Appearance',{}).get('data') and not occupied and
            not (saved.keys() & {'Sprite','DropshipPointVisuals','DropshipWeaponPoint','DropshipElectronicSystemPoint'}) and
            (('DropshipWeaponPoint' in defaults and len(layers)==2 and layers[1].get('map')==['enum.DropshipWeaponPointLayers.Layer']) or
             ('DropshipElectronicSystemPoint' in defaults and len(layers)==3 and
              all(layer.get('state')==model['referenceState'] for layer in layers)))):
        instance['hullMountPose']='empty'
    else:
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Mounted equipment or a changed attachment layer requires its source visualizer')


def resolve_scene_pose(instance, model, defaults, saved):
    reason = rejection(instance, model, defaults, saved)
    if reason is not None:
        instance.pop('utilityMountPose', None)
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None,
                        matchKind='unmapped', unsupportedState=reason)
        return False
    instance['utilityMountPose'] = 'empty'
    return True


def share_vent_grilles(instances, variants, records):
    def location(entity):
        return (records[entity['id']]['components']['Transform'].get('parent'), *entity['position'],
                entity.get('renderYaw'), tuple(entity.get('renderOffset', (0,0,0))))
    modules = {location(e):e['id'] for e in instances if e['prototype'] in MOHAWK_MODULES
               and e.get('utilityMountPose')=='empty' and e.get('matchKind')=='exact'}
    if not modules:
        return
    for entity in instances:
        if (entity.get('modelId')!='CMU3DMapLifeSupportVent' or entity.get('matchKind')!='exact' or
                records[entity['id']]['components'].keys()-{'Transform'}):
            continue
        module = modules.get(location(entity))
        if module is not None:
            entity.update(geometryKey='$shared-mohawk-grille', sharedUtilityGrille=module)
            variants['$shared-mohawk-grille'] = []


def exact_owner(instance, model):
    source = instance['prototype']
    return (instance.get('matchKind') == 'exact' and (source == PROTOTYPE or source in MOHAWK_MODULES)
            and model.get('sourcePrototypes') == [source])


def rejection(instance, model, defaults, saved):
    if (not exact_owner(instance, model) or model.get('referenceRsi') != RSI or
            model.get('referenceState') != STATE):
        return 'Empty mount requires its exact utility-point prototype and base artwork'
    owners = {'Sprite', 'Appearance', 'DropshipUtilityPoint', 'DropshipPointVisuals'}
    if not owners <= defaults.keys() or saved.keys() - owners - {'Transform', 'ContainerContainer'}:
        return 'Unknown saved utility-point owner'

    def component(name):
        return {**defaults.get(name, {}), **saved.get(name, {})}

    sprite = component('Sprite')
    if (sprite.get('sprite') != RSI or sprite.get('layers') != LAYERS or
            sprite.keys() - {'type', 'sprite', 'layers', 'drawdepth'}):
        return 'Unknown saved utility-point sprite or layers'
    point = component('DropshipUtilityPoint')
    if (point.keys() - {'type', 'utilitySlotId'} or point.get('utilitySlotId', SLOT) != SLOT or
            component('DropshipPointVisuals').keys() - {'type'}):
        return 'Unknown utility slot or visual overrides'
    appearance = component('Appearance')
    if appearance.keys() - {'type', 'data'} or appearance.get('data', {}) not in ({}, EMPTY_APPEARANCE):
        return 'Mounted utility or unknown saved appearance requires the equipment visualizer'

    container = component('ContainerContainer')
    slots = container.get('containers', {})
    if container.keys() - {'type', 'containers'} or not isinstance(slots, dict) or slots.keys() - {SLOT}:
        return 'Unknown utility container data'
    if SLOT in slots:
        slot = slots[SLOT]
        if not isinstance(slot, dict) or slot.get('__type_tag__', 'ContainerSlot') != 'ContainerSlot':
            return 'Unknown utility slot type'
        if slot.keys() - {'__type_tag__', 'ent', 'ents', 'showEnts', 'occludes'}:
            return 'Unknown saved utility slot contents'
        try:
            if _containers(container)[SLOT]:
                return 'Installed utility requires the equipment visualizer'
        except ValueError:
            return 'Unreadable saved utility container contents'
    return None
