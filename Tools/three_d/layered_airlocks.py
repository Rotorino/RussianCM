"""Export and replay frames selected by the independent native airlock layers."""
import math
from layout import source_cardinal_turn
from placement import vector


def validate(model, validate_model, field='airlockLayers'):
    frames_by_state={}
    template={k:v for k,v in model.items() if k!=field}
    for name,pose in model[field].items():
        frames,delays=pose['frames'],pose['delays']
        if len(frames)!=len(delays) or not frames or any(not math.isfinite(t) or t<=0 for t in delays):
            raise ValueError(f'{name}: invalid layer timeline')
        frames_by_state[name]={'frames':[{'parts':validate_model({**template,'parts':f['parts']})['parts'] if f['parts'] else []}
                                         for f in frames],'delays':delays}
    if model['parts']!=frames_by_state[model['referenceState']]['frames'][0]['parts']:
        raise ValueError('Default airlock frame must match the selected stable base')
    return {**model,field:frames_by_state}


def model_document(model,build_document,field='airlockLayers'):
    from frame_animation import add_clips
    parts,groups,clips=[],{},[]
    for name,pose in model[field].items():
        changes=[];time=0
        for n,(frame,delay) in enumerate(zip(pose['frames'],pose['delays'],strict=True)):
            key=f'{name}:{n}'
            groups[key]=list(range(len(parts),len(parts)+len(frame['parts'])))
            parts.extend(frame['parts'])
            changes.append(dict(time=round(time,7),frame=key));time+=delay
        changes.append(dict(time=round(time,7),frame=f'{name}:0'))
        clips.append(dict(name=name,changes=changes,trigger='Individual RSI layer inspection'))
    doc,binary=build_document({**model,'parts':parts})
    if field in ('grilleLayers','foldingBarricadeLayers'):
        # All rods in one RSI frame share a clock. Animate their common parent.
        roots = []
        for key, children in groups.items():
            parent = len(doc['nodes'])
            doc['nodes'].append({'name': key, 'children': children, 'scale': [1, 1, 1]})
            groups[key] = [parent]
            roots.append(parent)
        doc['scenes'][0]['nodes'] = roots
    binary=add_clips(doc,binary,groups,clips,model['referenceState']+':0')
    if field == 'foldingBarricadeLayers' and model['referencePrototype'] == 'CMBarricadeMetal':
        # This companion represents saved barbed barricades. Its default scene displays both owners.
        wire_parent, = groups['metal_wire:0']
        doc['nodes'][wire_parent]['scale'] = [1, 1, 1]
        doc['extras']['visibleDefaultLayers'] = [model['referenceState'], 'metal_wire']
    return doc,binary


def saved_parts(entity,model,defaults,saved):
    def component(name):
        return {**defaults.get(name,{}),**saved.get(name,{})}
    if 'Sprite' in saved or component('Appearance').get('data') or entity.get('doorState') not in ('Open','Closed','Opening','Closing'):
        return None
    sprite=component('Sprite')
    if sprite.get('sprite')!=model['referenceRsi']:
        return None
    pose=entity['doorState']
    closed=pose=='Closed'
    air=component('Airlock');bolt=component('DoorBolt');power=component('ApcPowerReceiver')
    powered=not power.get('powerDisabled',False) and (not power.get('needsPower',True) or power.get('powered',False))
    locked=powered and bolt.get('boltsDown',False) and bolt.get('boltLightsEnabled',True) and closed
    emergency=powered and air.get('emergencyAccess',False)
    panel=component('WiresPanel').get('open',False)
    visible={
        'enum.DoorVisualLayers.Base':True,
        'enum.DoorVisualLayers.BaseUnlit':powered and not locked and not emergency and (pose!='Open' or air.get('openUnlitVisible',False)),
        'enum.WeldableLayers.BaseWelded':component('Weldable').get('isWelded',False),
        'enum.DoorVisualLayers.BaseBolted':locked,
        'enum.DoorVisualLayers.BaseEmergencyAccess':emergency and closed and not locked,
        'enum.WiresVisualLayers.MaintenancePanel':not panel if component('WiresVisuals').get('visibleWhenClosed',False) else panel,
        'enum.DoorVisualLayers.BaseEmagging':False,
        'enum.ElectrifiedLayers.HUD':False,
        'enum.ElectrifiedLayers.Sparks':False,
    }
    if component('Electrified').get('enabled',False):
        return None
    fire=component('Firelock')
    if fire:
        alarm=fire.get('pressure',False) or fire.get('temperature',False)
        bolts=bolt.get('boltsDown',False) and bolt.get('boltLightsEnabled',True) and bolt.get('powered',False)
        visible.update({
            'enum.DoorVisualLayers.BaseUnlit':not bolts and (pose in ('Closing','Opening') or alarm),
            'enum.DoorVisualLayers.BaseBolted':bolts,
            'enum.FirelockVisualLayersPressure.Base':fire.get('pressure',False),
            'enum.FirelockVisualLayersTemperature.Base':fire.get('temperature',False),
        })
    parts=[]
    depth=0
    for layer in sprite['layers']:
        if model.get('dockingAirlockClamp') and layer == {'state':'docking-clamp','offset':'0, -1'}:
            continue
        key,=layer['map']
        if key not in visible:return None
        shown=visible[key]
        if key=='enum.DoorVisualLayers.BaseEmergencyAccess' and not air.get('emergencyAccessLayer',True):
            shown=layer.get('visible',True)
        if not shown:continue
        base=key=='enum.DoorVisualLayers.Base'
        name=entity['referenceState'] if base else layer['state']
        if key=='enum.DoorVisualLayers.BaseUnlit' and (pose in ('Opening','Closing') or air.get('openUnlitVisible',False)):
            name=air.get(pose.lower()+'SpriteState',pose.lower()+'_unlit')
        if fire and key=='enum.DoorVisualLayers.BaseUnlit':
            field=pose.lower() if pose in ('Opening','Closing') else 'warning'
            name=fire.get(field+'LightSpriteState',(field if field!='warning' else 'closed')+'_unlit')
        if key=='enum.WiresVisualLayers.MaintenancePanel' and air and air.get('animatePanel',True):
            panel_pose=pose.lower() if pose in ('Opening','Closing') else 'open'
            name=air.get(panel_pose+'PanelSpriteState','panel_'+panel_pose)
        if layer.get('sprite',model['referenceRsi'])!=model['referenceRsi']:
            turn = source_cardinal_turn(entity['yaw']) if model.get('fixedAirlockFacing') else math.floor(entity['yaw']/(math.pi/2)+.5)
            direction=(0,2,1,3)[turn%4]
            prefix='external' if layer['sprite']==model.get('airlockOverlayRsi') else layer['sprite']
            directed=f'{prefix}/{direction}/{name}'
            name=directed if directed in model['airlockLayers'] else f'{prefix}/0/{name}'
        elif model.get('perLayerAirlockFacing'):
            direction=(0,2,1,3)[math.floor(entity['yaw']/(math.pi/2)+.5)%4]
            directed=f"{model['referenceRsi']}/{direction}/{name}"
            if directed in model['airlockLayers']:
                name=directed
        state=model['airlockLayers'].get(name)
        if not state:return None
        for raw_part in state['frames'][0]['parts']:
            p = {**raw_part, 'min': list(vector(raw_part['min'])), 'max': list(vector(raw_part['max']))}
            if base:
                parts.append(p)
            else:
                axis=0 if p['surfaceAxis']=='YZ' else 1
                low=p['min'][axis]-depth*.004
                high=p['max'][axis]+depth*.004
                for near,far in ((low-.002,low),(high,high+.002)):
                    lo,hi=list(p['min']),list(p['max'])
                    lo[axis],hi[axis]=near,far
                    face={**p,'min':lo,'max':hi}
                    face['unshaded']=layer.get('shader')=='unshaded'
                    parts.append(face)
        depth+=1
    return parts or None
