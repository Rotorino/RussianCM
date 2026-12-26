# CMU14 - map fixture review.
"""Resolve a dropped Marine uniform from the same camouflage owner as the stock sprite."""
from sprite_states import resolve_scene_pose


def resolve(instance, model, defaults, record, camouflage, normalize_tint, library):
    sprite = defaults.get('Sprite', {})
    owner = defaults.get('ItemCamouflage', {})
    variations = owner.get('camouflageVariations', {})
    overrides = set(record.get('componentTypes', ())) | set(record['components'])
    target = None
    if (instance.get('matchKind') == 'exact' and instance['prototype'] == 'JumpsuitMarine' and
            sprite.get('sprite') == model['referenceRsi'] and not record.get('missingComponents') and
            not overrides.intersection({'Appearance','Sprite','ItemCamouflage','WebbingClothing','ContainerContainer'}) and
            not any(owner.get(k) for k in ('layers','states','colors')) and
            camouflage in ('Jungle','Desert','Snow','Classic','Urban')):
        candidate = library.get('CMU3DMapFoldedUniform'+camouflage)
        if candidate and candidate['referenceRsi'] == variations.get(camouflage):
            target = candidate
    if not target:
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Unknown uniform camouflage or attached layer')
        return False
    visible = dict(sprite,sprite=target['referenceRsi'])
    if not resolve_scene_pose(instance,target,dict(defaults,Sprite=visible),record['components'],normalize_tint):
        return False
    instance.update(modelId=target['id'],candidateModelIds=[target['id']])
    return True
