"""NavMapSystem.UpdateBeaconEnabledVisuals after SubFloorHideSystem visibility."""
RSI = 'Objects/Devices/station_beacon.rsi'
OWNERS = {
    'DefaultStationBeaconMedical',
    'DefaultStationBeaconRND',
    'DefaultStationBeaconServerRoom',
    'DefaultStationBeaconService',
    'DefaultStationBeaconSolars',
    'DefaultStationBeaconTEG',
    'DefaultStationBeaconUnanchored',
}


def resolve(instance, model, defaults, record):
    saved = record.get('components', {})
    anchored = {**defaults.get('Transform', {}), **saved.get('Transform', {})}.get('anchored', False)
    enabled = {**defaults.get('NavMapBeacon', {}), **saved.get('NavMapBeacon', {})}.get('enabled', True)
    sprite = defaults.get('Sprite', {})
    visual = defaults.get('GenericVisualizer', {}).get('visuals', {}).get('enum.NavMapBeaconVisuals.Enabled', {})
    # The YAML inventory has boolean keys. JSON snapshots carry lowercase strings.
    layer = visual.get('base') if isinstance(visual, dict) and set(visual) == {'base'} else None
    valid = isinstance(layer, dict) and (
        (all(type(k) is bool for k in layer) and layer == {True: {'state': 'blink'}, False: {'state': 'icon'}}) or
        layer == {'true': {'state': 'blink'}, 'false': {'state': 'icon'}})
    # Server ignores editor Sprite/Icon. The client's base layer receives the Boolean appearance data.
    if (instance.get('matchKind') != 'exact' or instance['prototype'] not in OWNERS or
            type(anchored) is not bool or type(enabled) is not bool or 'NavMapBeacon' not in defaults or
            record.get('missingComponents') or 'GenericVisualizer' in saved or
            sprite.get('sprite') != RSI or sprite.get('noRot') or
            set(sprite) - {'sprite', 'type', 'layers', 'drawdepth', 'noRot'} or
            sprite.get('layers') not in ([{'state': 'icon', 'map': ['base']}], [{'state': 'blink', 'map': ['base']}]) or
            not valid):
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Station beacon requires the stock navigation visualizer')
        return False
    state = 'blink' if anchored and enabled else 'icon'
    instance.update(spriteState=state, spriteFrame=0, referenceState=state, spriteStateTint='#FFFFFF')
    return True
