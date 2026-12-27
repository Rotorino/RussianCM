"""Unoccupied P-5200. Leave rider overlays and sprite edits to the stock visualizer."""
from author_map_blueloader import PREFIX, OWNER, STATE, ART


# CMU14 - saved damage below the first loader state leaves the open cab unchanged.
def _stock_empty_loader(saved, defaults):
    if set(saved) - {'Transform', 'Damageable'}:
        return False
    if 'Damageable' not in saved:
        return True

    component = saved['Damageable']
    if (defaults.get('Damageable') != {'type': 'Damageable'} or
            not isinstance(component, dict) or component.get('type') != 'Damageable' or
            set(component) != {'type', 'damage'}):
        return False
    damage = component['damage']
    if not isinstance(damage, dict) or set(damage) != {'types'}:
        return False
    types = damage['types']
    if not isinstance(types, dict) or set(types) != {'Blunt'}:
        return False
    amount = types['Blunt']
    if type(amount) is not int or amount < 0:
        return False

    states = defaults.get('CMUPowerLoader', {}).get('damageStates')
    thresholds = defaults.get('Destructible', {}).get('thresholds')
    if not states or not thresholds:
        return False
    for state in states:
        if not isinstance(state, dict) or type(state.get('damage')) is not int or amount >= state['damage']:
            return False
    for threshold in thresholds:
        trigger = threshold.get('trigger') if isinstance(threshold, dict) else None
        if (not isinstance(trigger, dict) or trigger.get('__type_tag__') != 'DamageTrigger' or
                type(trigger.get('damage')) is not int or amount >= trigger['damage']):
            return False
    return True


def fit_blue_loaders(instances,library,variants,records,defaults):
    for item in instances:
        key=item.get('modelId') or ''
        if not key.startswith(PREFIX+'0'):
            continue
        record=records[item['id']]
        sprite=defaults.get(item['prototype'],{}).get('Sprite',{})
        sections=[PREFIX+str(k)+key[len(PREFIX)+1:] for k in range(6)]
        if (item.get('matchKind')!='exact' or item['prototype']!=OWNER or
                # CMU14 prior: record.get('missingComponents') or set(record['components'])-{'Transform'} or
                record.get('missingComponents') or
                not _stock_empty_loader(record['components'], defaults.get(item['prototype'], {})) or
                not sprite.get('noRot') or sprite.get('offset') or sprite.get('sprite')!=ART or
                sprite.get('layers')!=[dict(state=STATE,map=['buckledLayer'])] or
                any(section not in library for section in sections)):
            item.update(modelId=None,modelStatus=None,matchKind='unmapped',baseModelId=key,
                        unsupportedState='Expected complete empty work loader with original strap layer')
            continue
        item['geometryKey']=key+':open'
        variants.setdefault(item['geometryKey'],[p for section in sections for p in library[section]['parts']])
        if not key.endswith('South'):
            continue
        parent=record['components']['Transform'].get('parent')
        west=pump=False
        dy=0.
        for other in instances:
            if other.get('matchKind')!='exact' or other['id']==item['id']:
                continue
            model=other.get('modelId') or ''
            if model not in ('CMU3DSolarisReinforcedStructuralWall','CMU3DFloorVentPumpEast',
                             'CMU3DHybrisaSpacePortReinforcedStructuralWall'):
                continue
            if records[other['id']]['components']['Transform'].get('parent')!=parent:
                continue
            x,y,z=(a-b for a,b in zip(other['position'],item['position']))
            if z!=0:
                continue
            if model=='CMU3DSolarisReinforcedStructuralWall':
                west|=abs(x+1)+abs(y)<.001
            elif model=='CMU3DFloorVentPumpEast':
                pump|=abs(x)+abs(y)<.001
            elif abs(x)<.25 and .5<y<.802:
                dy=min(dy,y-.802)
        # A full-width empty fork clears the west wall by 2 mm. Both feet
        # clear the vent's south lip in the adjacent free floor space.
        if pump and west:
            item['renderOffset']=[.502,-.51,0]
        elif dy:
            item['renderOffset']=[0,dy,0]
