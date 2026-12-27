"""Saved controller snapshot before power simulation updates the status lights."""
import math

RSI = '_RMC14/Structures/Power/apc.rsi'
PROTOTYPES = {'CMApc','CMApcNoPower','CMApcAlmayer'}
IDS = {'CMU3DMapAreaPower'+d for d in ('North','East','South','West')}
LAYERS = [{'state':'base','map':['base']},
          {'state':'panel','map':['enum.WiresVisualLayers.MaintenancePanel'],'visible':False}]
for name,state in (('ChargeState','display-charging'),('InterfaceLock','apcox-0'),('PanelLock','apcox-1'),
                   ('Equipment','apco0-2'),('Lighting','apco1-2'),('Environment','apco2-2')):
    LAYERS.append({'state':state,'shader':'unshaded','map':['enum.RMCApcSpriteLayers.'+name]})


def resolve(instance,model,defaults,record):
    from sprite_states import vector2
    saved = record['components']
    owner = {**defaults.get('SpriteSetRenderOrder',{}),**saved.get('SpriteSetRenderOrder',{})}
    sprite = defaults.get('Sprite',{})
    try:
        local = vector2(owner.get('offset') or sprite.get('offset','0,0'))
    except (ValueError,TypeError,OverflowError):
        local = None
    if (instance['prototype'] not in PROTOTYPES or instance.get('matchKind')!='exact' or
            record.get('missingComponents') or local is None or sprite.get('sprite')!=RSI or
            sprite.get('layers')!=LAYERS or set(sprite)-{'type','drawdepth','sprite','layers'} or
            {'Sprite','GenericVisualizer','RMCApc','Appearance','WiresPanel'}.intersection(saved)):
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='APC requires its audited sprite, power layers and render offset')
        return False
    state = 'display-charging'
    instance.update(spriteState=state,referenceState=state,spriteFrame=0,spriteStateTint='#FFFFFF')
    if any(local):
        c,s = math.cos(instance['yaw']),math.sin(instance['yaw'])
        instance['apcSpriteOffset'] = [c*local[0]-s*local[1],s*local[0]+c*local[1]]
    return True
