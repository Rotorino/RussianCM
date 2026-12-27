"""Resolve the saved recorder housing or cassette side and unspooled ribbon."""
from sprite_states import resolve_scene_pose

RECORDER='CMU3DMapUniversalRecorder'
TAPE='CMU3DMapRegulationTape'
SIDE='enum.UniversalRecorderTapeVisuals.Side'
UNSPOOLED='enum.UniversalRecorderTapeVisuals.Unspooled'


def tape_layers(layers,defaults,saved):
    runtime=saved.get('UniversalRecorderTapeRuntime')
    data=saved.get('Appearance',{}).get('data',{})
    if not isinstance(data,dict) or data.keys()-{SIDE,UNSPOOLED}:
        return None
    values=dict(data)
    if runtime is not None:
        if runtime.keys()-{'type','side','unspooled','usedCapacity','otherSideUsedCapacity',
                           'frontName','backName','entries','otherSideEntries'}:
            return None
        published={SIDE:runtime.get('side','Front'),UNSPOOLED:runtime.get('unspooled',False)}
        if any(value!=published[key] for key,value in values.items()):
            return None
        values=published
    if values.get(SIDE,'Front') not in ('Front','Back') or type(values.get(UNSPOOLED,False)) is not bool:
        return None
    result=[dict(layer) for layer in layers]
    visuals=defaults.get('GenericVisualizer',{}).get('visuals',{})
    for key,value in values.items():
        index,field=(0,'state') if key==SIDE else (1,'visible')
        layer_key='enum.UniversalRecorderTapeVisualLayers.'+('Base' if index==0 else 'Ribbon')
        mapping=visuals.get(key,{})
        if set(mapping)!={layer_key}:
            return None
        # Stock uses obj.ToString() and only parses the *layer* key as an enum reference.
        updates={str(k):v for k,v in mapping[layer_key].items()}.get(str(value),{})
        if not isinstance(updates,dict) or updates.keys()-{field}:
            return None
        result[index].update(updates)
    return result


def resolve(entity,model,defaults,record,normalize_tint):
    saved=record['components']
    sprite={**defaults.get('Sprite',{}),**saved.get('Sprite',{})}
    layers=sprite.get('layers',[])
    tape=model['id']==TAPE
    if tape and isinstance(layers,list) and len(layers)==2 and all(isinstance(layer,dict) for layer in layers):
        layers=tape_layers(layers,defaults,saved)
        if layers is not None:
            saved={k:v for k,v in saved.items() if k not in ('UniversalRecorderTapeRuntime','Appearance')}
    mapped='UniversalRecorderTapeVisualLayers' if tape else 'UniversalRecorderVisualLayers'
    valid=(entity['matchKind']=='exact' and not record.get('missingComponents') and
           not any(set(saved.get(k,{}))-{'type'} for k in ('UniversalRecorderRuntime','UniversalRecorderTapeRuntime','UniversalRecorder',
                                           'UniversalRecorderTape','ContainerContainer','GenericVisualizer','ItemSlots')) and
           not sprite.get('enableOverrideDir') and isinstance(layers,list) and len(layers)==(2 if tape else 1))
    if valid:
        basis=layers[0]
        valid=(isinstance(basis,dict) and basis.get('map')==['enum.'+mapped+'.Base'] and basis.get('visible',True)
               and basis.get('state') in model['spriteStates'] and basis.get('state')!='ribbon_overlay')
    if valid and tape:
        ribbon=layers[1]
        valid=(isinstance(ribbon,dict) and not set(ribbon)-{'state','map','visible'} and
               ribbon.get('map')==['enum.UniversalRecorderTapeVisualLayers.Ribbon'] and
               ribbon.get('state')=='ribbon_overlay' and type(ribbon.get('visible',True)) is bool)
    if not valid:
        entity.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                      unsupportedState='Recorder requires its mapped source layers and known saved owner state')
        return False
    if not resolve_scene_pose(entity,model,defaults,{**saved,'Sprite':{**sprite,'layers':[basis]}},normalize_tint):
        return False
    if tape:
        entity['unspooledRibbon']=ribbon.get('visible',True)
    return True
