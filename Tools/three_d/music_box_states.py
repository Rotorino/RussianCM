"""Map previews use the saved jukebox layer before the runtime power update."""
from author_map_musicboxes import ART,BANDS,OWNER,PREFIX


def saved_state(item,model,owner,record,library):
    saved=record['components']
    sprite=owner.get('Sprite',{})
    jukebox=owner.get('Jukebox',{})
    if (item.get('matchKind')!='exact' or item['prototype']!=OWNER or record.get('missingComponents') or
            set(saved)-{'Transform','RMCPowerReceiver'} or
            saved.get('RMCPowerReceiver',{}) not in ({},dict(type='RMCPowerReceiver')) or
            sprite!=dict(type='Sprite',sprite=ART,layers=[dict(state='off',map=['enum.JukeboxVisualLayers.Base'])]) or
            any(jukebox.get(k+'State')!=k for k in ('on','off','select')) or
            any(library.get(PREFIX+band,{}).get('referencePrototype')!=OWNER for band in BANDS)):
        item.update(modelId=None,modelStatus=None,matchKind='unmapped',baseModelId=model['id'],
                    unsupportedState='Expected a stock jukebox with no saved visual overrides')
        return False
    item.update(spriteState='off',spriteFrame=0,referenceState='off',spriteStateTint='#FFFFFF')
    return True


def assemble(instances,library,variants):
    for item in instances:
        if item.get('modelId')!=PREFIX+'Selector':
            continue
        state=item['spriteState']
        key=PREFIX+':assembled:'+state
        if key not in variants:
            variants[key]=[p for band in BANDS
                           for p in library[PREFIX+band]['spriteStates'][state]['frames'][0]['parts']]
        item['geometryKey']=key
