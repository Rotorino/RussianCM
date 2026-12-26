"""Only the drain buffer is visible. Water in the supply tank never fills the bowl."""


def dry_basin(model, instance, defaults, record):
    sprite = defaults.get('Sprite', {})
    visual = defaults.get('SolutionContainerVisuals', {})
    saved = set(record.get('componentTypes', ())) | set(record.get('components', {}))
    return (instance.get('matchKind') == 'exact' and instance['prototype'] in model['sourcePrototypes'] and
            sprite.get('sprite') == model['referenceRsi'] and set(sprite) <= {'type','sprite','layers'} and
            sprite.get('layers') == [{'state':model['referenceState']},
                                     {'map':['enum.SolutionContainerLayers.Fill'],'state':'sink-fill-1','visible':False}] and
            visual.get('solutionName') == 'drainBuffer' and visual.get('fillBaseName') == 'sink-fill-' and
            visual.get('maxFillLevels') == 1 and
            defaults.get('SolutionManager',{}).get('solutions') == ['SolutionDrainNormal'] and
            not record.get('missingComponents') and not saved.intersection({
                'Sprite','Appearance','SolutionContainerVisuals','SolutionManager','ContainerContainer','Solution','Drain'}))
