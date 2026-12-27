# CMU14 - saved fixture artwork and contact validation.
"""Unmodified stock canisters at map initialization."""
from gas_canister_states import pressure_level
from sprite_states import resolve_scene_pose


def resolve(item,model,defaults,record,normalize_tint):
    saved = record['components']
    try:
        sprite = defaults['Sprite']
        base = model['referenceState']
        state = 'can-o'+str(pressure_level(defaults['GasCanister']['air']))
        lock = defaults['Lock']['locked']
        key = 'locked' if lock else 'unlocked'
        visuals = defaults['GenericVisualizer']['visuals']
        lock_states = visuals['enum.LockVisuals.Locked']['locked']
        lamps = visuals['enum.GasCanisterVisuals.PressureState']['pressureLight']
        level = int(state[-1])
        valid = (item['matchKind']=='exact' and not record.get('missingComponents') and
                 not set(record.get('componentTypes',saved)).difference({'Transform','MetaData'}) and
                 set(saved)<= {'Transform','MetaData'} and
                 not saved.get('Transform',{}).get('anchored',defaults['Transform'].get('anchored')) and
                 sprite['sprite']==model['referenceRsi']=='Structures/Storage/canister.rsi' and
                 sprite.get('noRot') is True and sprite['layers']==[
                     dict(state=base),
                     dict(state='paper',visible=False,map=['enum.PaperLabelVisuals.Layer']),
                     dict(state='integrity-unshaded-0',visible=False,shader='unshaded',
                          map=['enum.MaxPressureVisualLayers.BaseUnshaded']),
                     dict(state='mask-'+base,visible=False,map=['enum.MaxPressureVisualLayers.Base'])] and
                 type(lock) is bool and lock_states.get(lock,lock_states.get(str(lock).lower()))==
                    dict(state=key,shader='unshaded') and
                 lamps.get(level,lamps.get(str(level)))==dict(state=state,shader='unshaded') and
                 all(any(p['label']==key for p in frame['parts']) for frame in model['spriteStates'][state]['frames']))
    except (KeyError,ValueError,OverflowError,TypeError,AttributeError):
        valid=False
    if not valid:
        item.update(modelId=None,baseModelId=model['id'],modelStatus=None,matchKind='unmapped',
                    unsupportedState='Unverified canister mixture, accessory or sprite override')
        return False
    visible=dict(sprite,layers=[dict(state=base)])
    if not resolve_scene_pose(item,model,defaults,dict(saved,Sprite=visible),normalize_tint):
        return False
    item.update(spriteState=state,referenceState=state)
    return True
