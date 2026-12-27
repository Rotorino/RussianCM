"""Resolve the computer display and independently opened wiring panel on saved arcade cabinets."""
import math
from sprite_states import vector2


def resolve(entity, model, defaults, record, tint):
    saved = record['components']
    sprite={**defaults.get('Sprite',{}),**saved.get('Sprite',{})}
    screen=model['referenceState']
    layers=sprite.get('layers',[])
    keys=('computerLayerBody','computerLayerScreen','enum.WiresVisualLayers.MaintenancePanel')
    try:
        if (entity['matchKind']!='exact' or record.get('missingComponents') or len(layers)!=3 or
            sprite.get('sprite')!=model['referenceRsi'] or sprite.get('visible',True) is not True or
            any(sprite.get(k) for k in ('granularLayersRendering','enableOverrideDir','postShader','postShaders','noRot','snapCardinals')) or
            vector2(sprite.get('offset',(0,0)))!=(0,0) or vector2(sprite.get('scale',(1,1)))!=(1,1) or
            float(str(sprite.get('rotation',0)).removesuffix('rad'))!=0 or
            any(l.get('map')!=[key] or l.get('state')!=state or set(l)-{'map','state','visible','shader'}
                for l,key,state in zip(layers,keys,('arcade',screen,'panel'))) or
            not layers[0].get('visible',True) or any(layers[i].get('shader') for i in (0,2)) or
            layers[1].get('shader') not in (None,'unshaded')):
            raise ValueError
        appearance=saved.get('Appearance',{}).get('data',{})
        if set(appearance)-{'enum.ComputerVisuals.Powered'}:
            raise ValueError
        receiver={**defaults.get('ApcPowerReceiver',{}),**saved.get('ApcPowerReceiver',{})}
        powered=appearance.get('enum.ComputerVisuals.Powered',not receiver.get('needsPower',True))
        panel=saved.get('WiresPanel',{}).get('open',layers[2].get('visible',False))
        if type(powered) is not bool or type(panel) is not bool:
            raise ValueError
        color=tint(sprite.get('color','#FFFFFF'))
    except (TypeError,ValueError,AttributeError):
        entity.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                      unsupportedState='Arcade requires its mapped body, game display and service panel')
        return False
    state=screen if powered else 'arcade'
    entity.update(spriteState=state,spriteFrame=0,referenceState=state,spriteStateTint=color,arcadePanel=panel)
    yaw=entity['yaw']
    if math.floor(yaw/(math.pi/2)+.5)%4==3:
        entity['materialOffset']=[math.sin(yaw)/32,-math.cos(yaw)/32]
    return True
