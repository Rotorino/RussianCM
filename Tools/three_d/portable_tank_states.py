# CMU14 - map fixture review.
"""Only an unchanged portable tank can prove its unadorned saved appearance."""
from sprite_states import resolve_scene_pose


def resolve(instance, model, defaults, record, normalize_tint):
    components = record['components']
    saved = set(record.get('componentTypes', ())) | set(components)
    if (instance.get('matchKind') != 'exact' or instance['prototype'] != model['referencePrototype'] or
            record.get('missingComponents') or
            saved.intersection({'Appearance','Sprite','GasTank','GasMaxPressure','MaxPressureVisuals'})):
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Modified tank needs the current indicator layers')
        return False
    return resolve_scene_pose(instance,model,defaults,components,normalize_tint)
