"""World layers of CMStorageVisualizer on an initialized map with no open UI."""
from sprite_states import resolve_scene_pose


def resolve(instance, model, defaults, record, camouflage, normalize_tint, library):
    sprite = defaults.get('Sprite', {})
    visual = defaults.get('CMStorageVisualizer', {})
    owner = defaults.get('ItemCamouflage', {})
    variations = owner.get('camouflageVariations', {})
    bag = model['id'].startswith('CMU3DMapCarryBag')
    opened, closed = ('open','closed') if bag else ('half','full')
    layers = [{'state':'icon'}, {'state':opened,'map':['openLayer']}, {'state':closed,'map':['closedLayer']}]
    # CMU14 - preserve saved fixture clearances.
    pouch = model['id'].startswith('CMU3DMapCarryBagPouch')
    if pouch:
        layers[1],layers[2] = layers[2],layers[1]
    saved = set(record.get('componentTypes', ())) | set(record['components'])
    components = record['components']
    # The Bosenmori mapper replaced only the server-side Sprite. Storage
    # and camouflage replicate their own states without replacing the client RSI.
    if (model['id'] == 'CMU3DMapFieldBeltPouch' and instance['prototype'] == 'RMCBeltUtilityGeneral' and
            components.get('Sprite') == dict(type='Sprite', state='source',
                                               sprite='CMU14/Bosenmori/Exact/9a5feba9e37e22bd2edd.rsi') and
            saved <= {'Transform', 'Sprite', 'Clothing'}):
        saved.discard('Sprite')
        components = {k:v for k,v in components.items() if k!='Sprite'}
    # CMU14 - saved map fixtures.
    # The cash-only drop pouch changes capacity and filtering, without adding
    # contents. The mapper-only Sprite replacement is absent on a stock client.
    if (model['id'] == 'CMU3DMapCarryBagPouchSmallDrop' and instance['prototype'] == 'RMCPouchGeneral' and
            components.get('Storage') == dict(type='Storage', maxItemSize='Small', grid=['0,0,5,1'],
                                               whitelist=dict(components=['Cash'])) and
            components.get('Sprite') == dict(type='Sprite', state='source', offset='-0.21875,0.375',
                                              sprite='CMU14/Bosenmori/Exact/ef9bbb858b986660a9c0.rsi') and
            saved <= {'Transform', 'Item', 'Sprite', 'Storage'}):
        saved.difference_update(('Sprite', 'Storage'))
        components = {k:v for k,v in components.items() if k not in ('Sprite', 'Storage')}
    # ServerComponentFactory ignores mapper Sprite data. Neither storage
    # overlays nor the camouflage system transmit these planar offsets.
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if (bag and instance['prototype'] in ('RMCSatchelNorm','RMCBackpackRCMSmall') and
    if (bag and (pouch or instance['prototype'] in ('RMCSatchelNorm','RMCBackpackRCMSmall')) and
            set(components.get('Sprite',{})) == {'type','offset'}):
        saved.discard('Sprite')
        components = {k:v for k,v in components.items() if k!='Sprite'}
    if bag and ('EntityTableContainerFill' in saved or 'EntityTableContainerFill' in defaults or
                'RMCIdLockableStorage' in defaults):
        saved.add('Storage')
    target = None
    if (instance.get('matchKind') == 'exact' and instance['prototype'] in model['sourcePrototypes'] and
            sprite.get('sprite') == model['referenceRsi'] and sprite.get('layers') == layers and
            visual.get('storageOpen') == 'openLayer' and visual.get('storageClosed') == 'closedLayer' and
            not visual.get('showOpenClosedWhenEmpty') and not visual.get('storageEmpty') and
            not record.get('missingComponents') and not saved.intersection({
                'Sprite','Appearance','ItemCamouflage','Storage','ContainerContainer','StorageFill','CMStorageVisualizer'}) and
            not any(owner.get(key) for key in ('layers','states','colors')) and
            (not variations or camouflage in variations)):
        path = variations.get(camouflage, sprite['sprite'])
        target = next((m for m in (library.get(model['id']+suffix) for suffix in ('','Snow','Desert'))
                       if m and m['referenceRsi']==path), None)
    contents = defaults.get('StorageFill', {}).get('contents', [])
    if not target or contents and not any(item.get('id') and item.get('amount',1)>0 and
                                          item.get('prob',1)==1 for item in contents):
        instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                        unsupportedState='Carried storage needs known storage contents, layers and camouflage')
        return False
    state = closed if contents else 'icon'
    visible = dict(sprite, sprite=target['referenceRsi'], state=state, layers=[dict(state=state)])
    if not resolve_scene_pose(instance, target, dict(defaults, Sprite=visible), components, normalize_tint):
        return False
    instance.update(modelId=target['id'], candidateModelIds=[target['id']])
    return True
