"""Resolve the cabinet, luminous display and maintenance panel independently."""
from sprite_states import vector2

CASH = {'AU14CashVendorSnackMachine', 'CMUCashVendorCigsElectro', 'AU14CashVendorCigarettes'}
MAPS = ('enum.VendingMachineVisualLayers.Base', 'enum.VendingMachineVisualLayers.BaseUnshaded',
        'enum.WiresVisualLayers.MaintenancePanel')


def resolve(instance, model, defaults, record, normalize_tint):
    saved = record['components']
    sprite = {**defaults.get('Sprite', {}), **saved.get('Sprite', {})}
    cash = instance['prototype'] in CASH or model['id'].startswith('CMU3DShopCabinet')
    circuits = model['id']=='CMU3DShopCabinetShipCircuits'
    chess = model['id']=='CMU3DShopCabinetShipChess'
    layers = sprite.get('layers', [])
    try:
        valid = (instance['matchKind'] == 'exact' and not record.get('missingComponents')
                 and not saved.get('Appearance', {}).get('data')
                 and not {'WiresPanel','WiresVisuals','VendingMachine','VendingMachineVisuals',
                          'GenericVisualizer'}.intersection(record.get('componentTypes', saved))
                 and sprite.get('sprite') == model['referenceRsi']
                 and sprite.get('visible', True) and not sprite.get('noRot')
                 and sprite.get('snapCardinals', False) == (not cash)
                 and not any(sprite.get(k) for k in ('granularLayersRendering','enableOverrideDir','postShader','postShaders'))
                 and vector2(sprite.get('scale',(1,1))) == (1,1) and vector2(sprite.get('offset',(0,0))) == (0,0)
                 and float(str(sprite.get('rotation',0)).removesuffix('rad')) == 0
                 and isinstance(layers,list) and len(layers) == (2 if cash else 3))
        if valid:
            for i,layer in enumerate(layers):
                if (not isinstance(layer,dict) or set(layer)-{'state','map','shader','visible'}
                        or layer.get('map') != (None if cash and not circuits else [MAPS[i]])
                        or layer.get('shader') != ('unshaded' if i==1 and not chess else None)
                        or type(layer.get('visible',True)) is not bool):
                    valid = False
                    break
        if valid:
            basis, light = layers[:2]
            visible = light.get('visible',True)
            valid = (basis.get('visible',True) and basis.get('state') in ('off','broken')
                     and light.get('state') in ('off','normal-unshaded')
                     and (not visible or basis['state']=='off')
                     and (cash or layers[2].get('state')=='panel')
                     and (not cash or (basis['state']=='off' and light['state']=='normal-unshaded')))
        tint = normalize_tint(sprite.get('color','#FFFFFF'))
    except (KeyError,TypeError,ValueError,AttributeError):
        valid = False
    if not valid:
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Vendor requires its source cabinet, display and service layers')
        return False
    state = light['state'] if visible else basis['state']
    instance.update(spriteState=state,spriteFrame=0,referenceState=state,spriteStateTint=tint,
                    vendorBrightOff=visible and state=='off',vendorServicePanel=not cash and layers[2].get('visible',True))
    return True


def compose(entity, model, parts, key):
    if entity['vendorBrightOff']:
        parts = [{**p,'unshaded':True} if p.get('surface') and p['label'].endswith(' face') else p for p in parts]
        key += ':bright-off'
    if entity['vendorServicePanel']:
        covers = [p for p in model['spriteStates']['panel']['frames'][0]['parts'] if p['label']=='Wiring panel']
        if covers:
            parts = [*parts,*covers]
            key += ':panel'
    return parts,key
