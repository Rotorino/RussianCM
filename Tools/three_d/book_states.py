"""Stock world covers. PaperVisuals affects the reading interface only."""
RSI = 'Objects/Misc/books.rsi'
COVERS = {
    'BookAtmosDistro': [
        {'state': 'paper'},
        {'state': 'cover_base', 'color': '#366ed6'},
        {'state': 'decor_wingette', 'color': '#2739b0'},
        {'state': 'icon_atmos'},
        {'state': 'icon_corner', 'color': 'gold'},
    ],
    'BookBartendersManual': [
        {'state': 'paper'},
        {'state': 'cover_base', 'color': '#004848'},
        {'state': 'decor_wingette', 'color': '#006666'},
        {'state': 'icon_bar'},
    ],
    'BookBase': [
        {'state': 'paper'},
        {'state': 'cover_base', 'color': '#332d27', 'map': ['cover']},
        {'state': 'decor_wingette', 'color': '#453f3a', 'map': ['decor']},
        {'state': 'icon_text', 'map': ['icon']},
        {'state': 'overlay_null', 'map': ['overlay']},
    ],
    'BookEngineersHandbook': [
        {'state': 'paper'},
        {'state': 'cover_base', 'color': '#6c4718'},
        {'state': 'decor_wingette', 'color': '#b5913c'},
        {'state': 'icon_wrench'},
        {'state': 'icon_corner', 'color': 'gold'},
    ],
    'BookMedicalReferenceBook': [
        {'state': 'paper'},
        {'state': 'cover_base', 'color': '#cccccc'},
        {'state': 'decor_wingette', 'color': '#f7f7f7'},
        {'state': 'icon_medical', 'color': '#58abcc'},
    ],
    'BookScientistsGuidebook': [
        {'state': 'paper'},
        {'state': 'cover_base', 'color': '#542485'},
        {'state': 'decor_wingette_circle', 'color': '#be69f0'},
        {'state': 'icon_dna'},
    ],
    'BookSecurity': [
        {'state': 'paper'},
        {'state': 'cover_base', 'color': '#ab1515'},
        {'state': 'decor_wingette', 'color': '#e05334'},
        {'state': 'icon_stunbaton'},
    ],
    'BookSpaceLaw': [
        {'state': 'paper'},
        {'state': 'cover_strong', 'color': '#87011c'},
        {'state': 'icon_law', 'color': '#f7d61a'},
    ],
}


def resolve(instance, model, defaults, record):
    owner = instance['prototype']
    sprite = defaults.get('Sprite', {})
    saved = record.get('components', {})
    # Robust.Server ignores Sprite. None of the bound books has a system
    # replicating a new cover, pigment or offset from a saved Sprite or Icon.
    if (owner not in COVERS or model['referencePrototype']!=owner or instance.get('matchKind')!='exact' or
            sprite.get('sprite')!=RSI or sprite.get('layers')!=COVERS[owner] or
            set(sprite)-{'type','drawdepth','sprite','layers','noRot'} or sprite.get('noRot') or
            record.get('missingComponents') or
            {'Appearance','GenericVisualizer','RandomSprite'}.intersection(set(defaults)|set(saved)|set(record.get('componentTypes',()))) or
            set(saved.get('Sprite',{}))-{'type','offset','layers','sprite'}):
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Book requires the original layered client cover')
        return False
    instance.update(spriteState='paper',spriteFrame=0,referenceState='paper',spriteStateTint='#FFFFFF')
    return True
