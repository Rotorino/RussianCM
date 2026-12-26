"""Group only the complete six-owner Bush cabinet. Preserve every source record."""
from collections import defaultdict

PRIMARY='RMCChemStorageGroundWeYu'
CABINETS={PRIMARY:'CMU3DShipSupplyBankSouth','RMCChemStorageGround':'CMU3DWideChemicalStorage',
          **{'RMCChemStorage'+k:'CMU3DChemStorageSouthCloud' for k in ('Drinks','Medbay','OCP','Research')}}
SPRITE=dict(type='Sprite',sprite='_RMC14/Structures/Machines/chemical_storage.rsi',state='chemstorage',offset='0.5,0')


def group_cases(instances,records,defaults):
    groups=defaultdict(list)
    for e in instances:
        prototype=e['prototype']
        if prototype not in CABINETS or e.get('matchKind')!='exact' or e.get('modelId')!=CABINETS[prototype]:
            continue
        record=records[e['id']]
        if (set(record['components'])!={'Transform'} or record.get('missingComponents') or
                defaults.get(prototype,{}).get('Sprite')!=SPRITE or abs(e['yaw'])>1e-6):
            continue
        local=record['components']['Transform']
        if not local.get('parent'):
            continue
        groups[local['parent'],local.get('pos') if isinstance(local.get('pos'),str) else tuple(e['position'])].append(e)
    for members in groups.values():
        if len(members)!=6 or {e['prototype'] for e in members}!=set(CABINETS):
            continue
        primary=next(e for e in members if e['prototype']==PRIMARY)
        if any(e['position']!=primary['position'] for e in members):
            continue
        for e in members:
            if e!=primary:
                e['sharedCabinet']=primary['id']
        primary['cabinetOwners']=sorted(e['id'] for e in members)
