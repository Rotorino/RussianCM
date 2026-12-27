# CMU14 - saved fixture artwork and contact validation.
"""Saved covered connector plates. A revealed pipe remains a layered runtime appearance."""
PORTS = frozenset(('CMUGasPort','GasPort'))
STATE = 'gasCanisterPort'
ART = 'Structures/Piping/Atmospherics/gascanisterport.rsi'
ALWAYS = 'enum.SubfloorLayers.FirstLayer'


def resolve(instance,model,default,record,normalize_tint,exposed):
    from sprite_states import resolve_scene_pose
    sprite = default.get('Sprite',{})
    saved = record['components']
    layers = [dict(sprite='Structures/Piping/Atmospherics/pipe.rsi',state='pipeUnaryConnectors',
                   map=['enum.PipeVisualLayers.Pipe']),dict(state=STATE,map=[ALWAYS])]
    if (exposed is not False or record.get('missingComponents') or 'GasPort' not in default or
            sprite.get('sprite')!=ART or sprite.get('layers')!=layers or
            model.get('referenceRsi')!=ART or model.get('referenceState')!=STATE or
            set(record.get('componentTypes',saved)) & {'Sprite','SubFloorHide','PipeAppearance','PipeColorVisuals',
                                                       'AtmosPipeLayers','GenericVisualizer','Appearance'}):
        instance.update(modelId=None,baseModelId=model['id'],modelStatus=None,matchKind='unmapped',
                        unsupportedState='Connector port has exposed pipe or unverified layers')
        return False
    # PipeColorVisualizerSystem changes the hidden pipe only.
    visible = dict(sprite,visible=True,layers=[dict(state=STATE)])
    return resolve_scene_pose(instance,model,default,dict(saved,Sprite=visible),normalize_tint)
