"""Compose only stock wheelchair layers in the selected RSI direction."""
from author_map_wheelchairs import ART, IDS, OWNER


def assemble(instances,library,variants,records,defaults):
    for item in instances:
        uid=item.get('modelId')
        if uid not in IDS:
            continue
        record=records[item['id']]
        sprite=defaults.get(OWNER,{}).get('Sprite')
        direction=IDS.index(uid)
        panels=[library.get(uid+(str(i) if i else ''),{}) for i in range((3,2,4,4)[direction])]
        if (item.get('matchKind')!='exact' or item['prototype']!=OWNER or record.get('missingComponents') or
                set(record['components'])-{'Transform'} or
                sprite!=dict(type='Sprite',sprite=ART,noRot=True,drawdepth='Objects',layers=[dict(state='wheelchair')]) or
                any(p.get('referencePrototype')!=OWNER or p.get('referenceRsi')!=ART or
                    p.get('referenceState')!='wheelchair' or p.get('referenceDirection')!=direction for p in panels)):
            item.update(modelId=None,modelStatus=None,matchKind='unmapped',baseModelId=uid,
                        unsupportedState='Expected the unmodified wheelchair layer and matching directional sections')
            continue
        key=uid+':assembled'
        variants[key]=[part for p in panels for part in p['parts']]
        item['geometryKey']=key
