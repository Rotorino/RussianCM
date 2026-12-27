"""Reproduce the stock indicators on the empty SMES at map initialization."""
from sprite_states import vector2

LAYERS = [
    {'state':'smes'},
    {'map':['enum.SmesVisualLayers.Charge'], 'state':'smes-og1', 'shader':'unshaded', 'visible':False},
    {'map':['enum.SmesVisualLayers.Input'], 'state':'smes-oc0', 'shader':'unshaded'},
    {'map':['enum.SmesVisualLayers.Output'], 'state':'smes-op1', 'shader':'unshaded'},
]


def resolve(entity, model, defaults, record, normalize_tint):
    saved = record['components']
    sprite = {**defaults.get('Sprite', {}), **saved.get('Sprite', {})}
    battery = {**defaults.get('Battery', {}), **saved.get('Battery', {})}
    try:
        tint = normalize_tint(sprite.get('color', '#FFFFFF'))
        valid = (entity['matchKind'] == 'exact' and not record.get('missingComponents')
                 and entity['prototype'] == 'CMSMESEmpty' and battery.get('startingCharge') == 0
                 and not {'Battery','Appearance','Smes','PowerNetworkBattery'}.intersection(
                     record.get('componentTypes', saved))
                 and sprite.get('sprite') == model['referenceRsi'] and sprite.get('layers') == LAYERS
                 and sprite.get('visible', True) and sprite.get('snapCardinals') and not sprite.get('noRot')
                 and vector2(sprite.get('offset', (0,0))) == (0,0)
                 and vector2(sprite.get('scale', (1,1))) == (1,1)
                 and str(sprite.get('rotation', 0)) in ('0','0.0','0 rad')
                 and not any(sprite.get(k) for k in ('postShader','postShaders','enableOverrideDir','granularLayersRendering')))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        entity.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                      unsupportedState='SMES requires its stock empty battery and mapped display layers')
        return False
    entity.update(spriteState='smes', spriteFrame=0, referenceState='smes', spriteStateTint=tint)
    return True
