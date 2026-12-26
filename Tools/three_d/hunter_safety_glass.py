"""Inspect the imported Hunter safety glass and the actual states available to its smoothing layer."""


def model_document(model, build_document):
    from frame_animation import add_clips
    parts,groups=[],{}
    for name,state in model['hunterWindowStates'].items():
        groups[name]=list(range(len(parts),len(parts)+len(state)))
        parts.extend(state)
    document,binary=build_document({**model,'parts':parts})
    clips=[dict(name=name,changes=[dict(time=0,frame=name),dict(time=1,frame=name)],
                trigger='Original Sprite layer state') for name in groups]
    binary=add_clips(document,binary,groups,clips,model['referenceState'])
    document['extras']['sourceWindowStates']=list(groups)
    return document,binary


def saved_pose(entity,model,defaults,saved,missing):
    sprite={**defaults.get('Sprite',{}),**saved.get('Sprite',{})}
    removed={**defaults.get('RemoveComponents',{}),**saved.get('RemoveComponents',{})}
    if (not any(c.get('type')=='IconSmooth' for c in removed.get('components',[])) or
            'RemoveComponents' in missing or not sprite.get('noRot') or
            not sprite.get('enableOverrideDir') or sprite.get('overrideDir')!=('South','North','East','West')[model['referenceDirection']] or
            sprite.get('sprite')!=model['referenceRsi'] or sprite.get('layers')!=[{'state':'rwindow','color':'#912727'}] or
            sprite.get('color','#FFFFFF').upper()!=model['bakedSpriteTint'].upper() or 'Sprite' in saved):
        entity.update(baseModelId=model['id'],modelId=None,matchKind='unmapped',
                      unsupportedState='Hunter safety glass requires its original pinned layer and smoothing removal')
        return
    entity['referenceState']='rwindow'
