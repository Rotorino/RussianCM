"""CMU14: preserve linked lighter finish selections and the independent flame."""
ROOT = '_RMC14/Objects/Tools/Lighters/'
OWNERS = {'RMCLighter':ROOT+'basic.rsi', 'RMCZippo':ROOT+'zippo.rsi', 'RMCZippoGold':ROOT+'goldzippo.rsi'}
COLORS = tuple('lighter_'+c for c in 'crgyu')


def selection(choice):
    if isinstance(choice, dict) and len(choice) == 1:
        choice = next(iter(choice.values()))
    if (isinstance(choice, (list, tuple)) and len(choice) == 2 and
            choice[1] in (None, '#FFFFFF', '#FFFFFFFF')):
        return choice[0]


def resolve(instance, model, default, record, normalize_tint, preview):
    import hashlib
    import json
    from sprite_states import resolve_scene_pose

    def reject(reason):
        instance.update(modelId=None, baseModelId=model['id'], matchKind='unmapped',
                        modelStatus=None, unsupportedState=reason)
        return False

    saved = record['components']
    owner = instance['prototype']
    cheap = owner == 'RMCLighter'
    sprite = default.get('Sprite', {})
    layers = sprite.get('layers', [])
    state = 'lighter_c' if cheap else 'closed'
    opened = 'lighter_c_on' if cheap else 'open'
    if (instance['matchKind'] != 'exact' or record.get('missingComponents') or
            set(saved) & {'Sprite','GenericVisualizer','ToggleableVisuals'} or
            saved.get('Appearance', {}).get('data') or
            sprite.get('sprite') != OWNERS[owner] or
            default.get('ToggleableVisuals', {}).get('spriteLayer') != 'flame' or
            layers != [dict(state=state, map=['base']), dict(state=opened, map=['top'], visible=False),
                       dict(state=opened, map=['open'], visible=False),
                       dict(state='lighter_flame', map=['flame'], visible=False, shader='unshaded')]):
        return reject('Unsupported lighter layer or saved override')

    random = saved.get('RandomSprite', {})
    selected = random.get('selected', {})
    if cheap:
        pool = default.get('RandomSprite', {})
        expected = [{'base':{s:''}, 'top':{s+'_on':''}, 'open':{s+'_on':''}} for s in COLORS]
        if (pool.get('available') != expected or pool.get('getAllGroups') or pool.get('selected')
                or 'GenericVisualizer' in default):
            return reject('Unexpected disposable lighter pool')
        if set(random) - {'type','selected'}:
            return reject('Unrecognized lighter finish pool')
        if selected:
            if not isinstance(selected, dict) or set(selected) != {'base','top','open'}:
                return reject('Incomplete lighter finish group')
            state = selection(selected['base'])
            if state not in COLORS or any(selection(selected[k]) != state+'_on' for k in ('top','open')):
                return reject('Inconsistent lighter finish group')
        elif preview and not record.get('postMapInit') and 'Appearance' not in record.get('componentTypes', ()):
            seed, path = preview
            identity = json.dumps([seed, path, instance['id'], owner]).encode()
            state = COLORS[int.from_bytes(hashlib.sha256(identity).digest(), 'big') % len(COLORS)]
            instance.update(matchKind='scenery-preview', sceneryPreviewSeed=seed)
        else:
            return reject('Random lighter finish is not saved')
        instance['randomSpriteState'] = state
    elif random or 'RandomSprite' in default:
        return reject('Unexpected lighter finish owner')

    else:
        visual = default.get('GenericVisualizer', {}).get('visuals', {}).get('enum.ToggleableVisuals.Enabled', {})
        # Parsed YAML can use bool keys while cached map inventories use strings.
        visible = {name:{str(k).lower():v for k,v in changes.items()} for name,changes in visual.items()}
        lid = {'true':{'visible':True}, 'false':{'visible':False}}
        if visible != dict(open=lid, top=lid, base={'true':{'visible':False}, 'false':{'visible':True}}):
            return reject('Unknown lighter shell visualizer')
    active = {**default.get('ItemToggle', {}), **saved.get('ItemToggle', {})}.get('activated', False)
    if type(active) is not bool:
        return reject('Invalid lighter activation')
    if active:
        # Only the branded shell has a GenericVisualizer. The cheap lighter
        # keeps its selected base under the independently toggled flame.
        instance['lighterBody'] = state if cheap else 'open'
        state = 'lighter_flame'
    source = dict(sprite, layers=[dict(state=state)])
    return resolve_scene_pose(instance, model, dict(Sprite=source),
                              {k:v for k,v in saved.items() if k not in ('RandomSprite','ItemToggle')},
                              normalize_tint)


def preview_matches(entity, model):
    state = entity.get('randomSpriteState')
    return (entity.get('prototype') == model.get('referencePrototype') == 'RMCLighter' and
            model.get('id') == 'CMU3DMapRMCLighter' and model.get('referenceRsi') == OWNERS['RMCLighter'] and
            state in COLORS and state in model.get('spriteStates', {}) and
            (entity.get('spriteState') == state or
             entity.get('spriteState') == 'lighter_flame' and entity.get('lighterBody') == state))
