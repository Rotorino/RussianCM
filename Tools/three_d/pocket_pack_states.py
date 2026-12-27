"""Source layer order for small packs, matchbooks, cases and tubes."""
ROOT = '_RMC14/Objects/Consumable/Smokeables/'
PACKS = {'RMCCigarettePack'+name: ROOT+'Cigarettes/'+sheet+'.rsi' for name,sheet in (
    ('ArcturianAce','arcturian_ace'), ('ElectroGolds','electro_golds'), ('EmeraldGreens','emerald_greens'),
    ('LadyFingers','lady_fingers'), ('LuckySloths','lucky_sloths'), ('SolRedsTurquoise','sol_reds'),
    ('WeYaGold','we_ya_gold_packet'))}
BOOKS = {'CMBrownMatchBook':'brown_matchbook', 'CMExecutiveSelectMatchbook':'executive_select_matchbook',
         'CMExecutiveWEYAMatchbook':'we_ya_matchbook'}
CASE = 'RMCTarbackCase'
TUBE = 'RMCTarbackTube'
BOX = 'RMCMatchboxFull'
OWNERS = {**PACKS, **{k:ROOT+'Matchboxes/'+v+'.rsi' for k,v in BOOKS.items()},
          CASE:ROOT+'Cigars/tarback_box.rsi', TUBE:ROOT+'Cigars/tarback_tube.rsi',
          BOX:ROOT+'Matchboxes/matchbox.rsi'}
PREFIX = 'CMU3DMapPocket'


def states(owner):
    if owner == TUBE:
        return ['tarbacktube', 'tarbacktube_empty']
    if owner == BOX:
        return ['matchbox', *(f'matchbox-{n}' for n in range(7))]
    if owner in BOOKS:
        return ['mpacket', *(f'mpacket{n}' for n in range(7))]
    return ['closed', 'open', *(f'cig{n}' for n in range(1, 6 if owner == CASE else 21))]


def source_layers(owner, state):
    # The reserved closeLayer is blank. Layer zero still paints under the
    # open lid. Composite counters reveal a prefix, not just the last layer.
    names = states(owner)
    if owner == TUBE or state == names[0]:
        return [state]
    if owner == BOX:
        return [names[0], state]
    return names[:names.index(state)+1]


def saved_state(owner, default, record):
    """Closed storage hides counters even when saved with some contents."""
    saved = record['components']
    sprite = default.get('Sprite', {})
    layers = sprite.get('layers', [])
    changed = set(record.get('componentTypes', ())) | saved.keys()
    if (record.get('missingComponents') or saved.get('Appearance', {}).get('data') or
            changed & {'GenericVisualizer','ItemCounter','StorageFillVisualizer','CMStorageVisualizer',
                       'StorageFill','EntityTableContainerFill','RandomSprite'} or
            set(saved.get('Sprite', {})) - {'type','offset'} or sprite.get('sprite') != OWNERS[owner] or
            sprite.get('noRot') or 'Storage' not in default or
            set(saved.get('Storage', {})) - {'type','storedItems'}):
        return None
    names = states(owner)
    if owner == TUBE:
        if (layers != [dict(state=names[1], map=['openLayer','emptyLayer']),
                       dict(state=names[0], map=['closedLayer'], visible=False)] or
                default.get('CMStorageVisualizer') != dict(type='CMStorageVisualizer', storageClosed='closedLayer',
                                                           storageOpen='openLayer', storageEmpty='emptyLayer')):
            return None
        stored = saved.get('Storage', {}).get('storedItems')
        container = saved.get('ContainerContainer', {}).get('containers', {}).get('storagebase')
        if stored is not None or container is not None:
            if not isinstance(stored, dict) or not isinstance(container, dict):
                return None
            ids = container.get('ents')
            if not isinstance(ids, list) or set(map(str, ids)) != set(map(str, stored)):
                return None
            return names[0] if ids else names[1]
        if record.get('postMapInit'):
            return names[1]
        # Both saved tubes are pre-init. StorageFill inserts one guaranteed cigar.
        return names[0] if default.get('StorageFill', {}).get('contents') == [{'id':'CMTarbackCigar'}] else None

    visuals = default.get('GenericVisualizer', {}).get('visuals', {})
    if owner == BOX:
        fill = 'enum.StorageFillLayers.Fill'
        if (layers != [dict(state=names[0]), dict(state=names[1], map=[fill], visible=False)] or
                default.get('StorageFillVisualizer', {}).get('fillBaseName') != names[0] or
                default.get('StorageFillVisualizer', {}).get('maxFillLevels') != 7):
            return None
        toggle = visuals.get('enum.StorageVisuals.Open', {}).get(fill, {})
        if {str(k).lower():v for k,v in toggle.items()} != {'true':{'visible':True}, 'false':{'visible':False}}:
            return None
    else:
        counter = default.get('ItemCounter', {})
        lid = dict(state=names[1], map=['openLayer'])
        if owner not in BOOKS:
            lid['visible'] = False
        if (not default['Storage'].get('hideStackVisualsWhenClosed', True) or
                visuals.get('enum.SharedBagOpenVisuals.BagState', {}).get('openLayer') !=
                {'Open':{'visible':True}, 'Closed':{'visible':False}} or
                not counter.get('composite') or counter.get('layerStates') != names[2:] or
                layers != [dict(state=names[0]), lid, *(dict(state=n, map=[n], visible=False) for n in names[2:])]):
            return None
    return names[0]


def resolve(instance, model, default, record, normalize_tint):
    from sprite_states import resolve_scene_pose
    owner = instance['prototype']
    state = saved_state(owner, default, record) if owner in OWNERS else None
    if not state or instance['matchKind'] != 'exact' or model['id'] != PREFIX+owner:
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Unknown pocket container contents or appearance')
        return False
    sprite = {**default['Sprite'], 'layers':[dict(state=state)]}
    sprite.pop('state', None)
    saved = record['components']
    return resolve_scene_pose(instance, model, dict(Sprite=sprite), saved, normalize_tint)
