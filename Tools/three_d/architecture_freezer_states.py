"""Use the pre-power freezer pose and the saved first-layer pipe color."""
from layout import source_cardinal_turn


def resolve(instance,model,defaults,record,library,normalize_tint):
    saved=record['components']
    sprite=defaults.get('Sprite',{})
    expected=[dict(state='freezerOff',map=['enum.PowerDeviceVisualLayers.Powered']),
              dict(state='freezerPanelOpen',map=['enum.WiresVisualLayers.MaintenancePanel']),
              dict(sprite=model['referenceRsi'],state='pipe',map=['enum.PipeVisualLayers.Pipe'],
                   renderingStrategy='Default')]
    helper=model['id']+'Pipe'+str((0,2,1,3)[source_cardinal_turn(instance['yaw'])])
    try:
        color=normalize_tint({**defaults.get('AtmosPipeColor',{}),**saved.get('AtmosPipeColor',{})}.get('color','#FFFFFF'))
    except ValueError:
        color=''
    if (instance['matchKind']!='exact' or record.get('missingComponents') or helper not in library or
            set(saved)-{'Transform','AtmosPipeColor','ApcPowerReceiver'} or len(color)!=7 or
            not sprite.get('snapCardinals') or not sprite.get('granularLayersRendering') or sprite.get('noRot') or
            sprite.get('layers')!=expected or sprite.get('sprite')!=model['referenceRsi'] or
            defaults.get('AtmosPipeLayers',{}).get('pipeLayer',0)!=0 or
            'GasThermoMachine' not in defaults or defaults.get('WiresPanel',{}).get('open',False)):
        instance.update(modelId=None,baseModelId=model['id'],modelStatus=None,matchKind='unmapped',
                        unsupportedState='Freezer needs its original casing, closed panel and primary connector')
        return False
    instance.update(scrubberPipe=helper,scrubberPipeTurn=0,scrubberPipeColor=color,
                    spriteState='freezerOff',spriteFrame=0,referenceState='freezerOff',spriteStateTint='#FFFFFF')
    return True
