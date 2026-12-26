"""The saved pileup is one RSI state with an entity-local offset baked into its geometry."""
from author_map_pileups import ART,OWNER,PREFIX,STATE

COUNT=31


def assemble(instances,library,variants,records,defaults):
    for item in instances:
        if item.get('modelId')!=PREFIX+'0':
            continue
        record=records[item['id']]
        sprite=defaults.get(OWNER,{}).get('Sprite',{})
        sections=[library.get(PREFIX+str(i)) for i in range(COUNT)]
        if (item['prototype']!=OWNER or item.get('matchKind')!='exact' or record.get('missingComponents') or
                set(record['components'])-{'Transform'} or
                sprite!=dict(type='Sprite',sprite=ART,state=STATE,offset='1.5, 1') or
                any(not s or s.get('referenceState')!=STATE or s.get('referencePrototype')!=OWNER for s in sections)):
            item.update(baseModelId=item['modelId'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Pileup requires the original offset, rotation and complete wreck geometry')
            continue
        key=PREFIX+':full'
        if key not in variants:
            variants[key]=[p for s in sections for p in s['parts']]
        item['geometryKey']=key


def clear_scrap(instances,records):
    piles=[i for i in instances if i.get('modelId')==PREFIX+'0' and i.get('geometryKey') and abs(i['yaw'])<.0001]
    if not piles:
        return
    # Nearest free positions at source pixel increments for the three
    # co-located scrap poses. Leave other orientations and grids alone.
    shifts={'CMU3DDecorFloorScrapwoodSouth':(0,-2,-6),
            'CMU3DPlanetCaveFloorBoard20':(0,-8,-6),
            'CMU3DDecorFloorCardboardWest':(2,0,-8)}
    for item in instances:
        if item.get('matchKind')!='exact' or item.get('modelId') not in shifts:
            continue
        anchor,dx,dy=shifts[item['modelId']]
        parent=records[item['id']]['components']['Transform'].get('parent')
        for pile in piles:
            if records[pile['id']]['components']['Transform'].get('parent')!=parent:
                continue
            x,y,z=(a-b for a,b in zip(item['position'],pile['position']))
            if abs(x-anchor)+abs(y)+abs(z)<.001:
                item['renderOffset']=[a+b for a,b in zip(item.get('renderOffset',(0,0,0)),(dx/32,dy/32,0))]
                break
