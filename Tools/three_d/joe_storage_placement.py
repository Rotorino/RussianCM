"""CMU14. Two Charon storage sites have an occupied bay and an empty backing at one anchor."""
from collections import defaultdict


def share_bays(instances, records):
    fixed = {
        'CMUCharonsCruciblePropInvulnWorkingJoeLargeStorage': 'CMU3DJoeStorageBluebag1',
        'CMUCharonsCruciblePropInvulnWorkingJoeLargeStorageWorkingJoeStorageBluebag2Alt': 'CMU3DJoeStorageBluebag2',
        'CMUCharonsCruciblePropInvulnWorkingJoeLargeStorageWorkingJoeStorageEmptyAlt': 'CMU3DJoeStorageEmpty',
    }
    sites = defaultdict(list)
    for item in instances:
        owner = item.get('prototype')
        if owner not in fixed or item.get('modelId') != fixed[owner] or item.get('matchKind') != 'exact':
            continue
        components = records[item['id']]['components']
        transform = components.get('Transform', {})
        if ('Sprite' in components or item.get('unsupportedState') or item.get('unappliedStateComponents')
                or not transform.get('parent') or 'pos' not in transform):
            continue
        sites[transform['parent'], tuple(item['position']), item['renderYaw']].append(item)
    for group in sites.values():
        if len(group) != 2:
            continue
        empty, occupied = sorted(group, key=lambda item: item['modelId'] != 'CMU3DJoeStorageEmpty')
        if empty['modelId'] != 'CMU3DJoeStorageEmpty' or occupied['modelId'] == empty['modelId']:
            continue
        empty.update(modelId=None, modelStatus=None, matchKind='unmapped',
                     baseModelId=empty['modelId'], sharedJoeBay=occupied['id'],
                     unsupportedState='Empty backing shares the occupied storage bay at this position')
