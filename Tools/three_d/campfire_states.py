"""Resolve the original fire layer from the saved Campfire owner at startup."""
from sprite_states import resolve_scene_pose

MODELS = {'CMU3DMapBrazier', 'CMU3DCampfireCloud'}


def resolve(entity, model, defaults, record, library, normalize_tint):
    saved = record['components']
    state = model['referenceState']
    sprite = {**defaults.get('Sprite', {}), **saved.get('Sprite', {})}
    fire = {**defaults.get('Campfire', {}), **saved.get('Campfire', {})}
    lit = fire.get('lit', False)
    layers = [{'state':state}, {'state':'burning', 'map':['burning'], 'visible':False}]
    visuals = defaults.get('GenericVisualizer', {}).get('visuals', {}).get('enum.CampfireVisuals.Lit', {})
    flags = visuals.get('burning', {})
    selected = library.get('CMU3DMapBurningCampfire') if state == 'campfire' else model
    if (entity['matchKind'] != 'exact' or record.get('missingComponents') or 'Campfire' not in defaults or
            set(saved) & {'GenericVisualizer', 'Appearance'} or type(lit) is not bool or
            sprite.get('layers') != layers or set(visuals) != {'burning'} or
            {str(k):v for k,v in flags.items()} != {'True':{'visible':True}, 'False':{'visible':False}} or
            selected is None):
        entity.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                      unsupportedState='Fire fixture requires its original case, burning layer and lit owner')
        return False
    chosen = {'state':'burning' if lit else state}
    if not resolve_scene_pose(entity, selected, defaults, {**saved, 'Sprite':{**sprite, 'layers':[chosen]}},
                              normalize_tint):
        return False
    entity.update(modelId=selected['id'], candidateModelIds=[selected['id']])
    return True
