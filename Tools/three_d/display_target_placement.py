"""Resolve contacts for freestanding cutouts at their original grid anchors."""
from collections import defaultdict
from placement import map_allocation_order, vector
from prefab_fitting_placement import rectangles, overlap

TARGETS = {'RMCTargetHuman','RMCTargetArmored','RMCTargetClown','RMCTargetSyndicate','RMCTargetXeno',
           'TargetStrange','CMUHunterShipPlacedRMCTargetHumanTargetHSouth'}
SUPPORTS = {
    'RMCCrateBase', 'ConveyorBelt', 'RMCCarpetBlue2',
    'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East',
    'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6East',
}


def apply(instances, library, variants, records):
    targets = defaultdict(list)
    hosts = defaultdict(list)
    for e in instances:
        model = e.get('modelId','')
        if e['matchKind'] != 'exact' or model not in library:
            continue
        if e['prototype'] not in TARGETS and e['prototype'] not in SUPPORTS:
            continue
        key = (records[e['id']]['components'].get('Transform',{}).get('parent'), *e['position'])
        if e['prototype'] in TARGETS:
            targets[key,model].append(e)
        elif e['prototype'] in SUPPORTS:
            hosts[key].append(e)

    if not targets:
        return
    participants = {e['id'] for stack in targets.values() for e in stack}
    participants.update(e['id'] for key,_ in targets for e in hosts[key])
    allocation = map_allocation_order(records,participants)
    for (key,_), stack in targets.items():
        # Identical centered sprites tie on depth, render order and screen bounds.
        # Keep their topmost saved owner at the front of the thin rack of cutouts.
        for index,e in enumerate(sorted(stack,key=lambda row:allocation[row['id']])):
            offset = list(e.get('renderOffset',(0,0,0)))
            offset[1] += ((len(stack)-1)/2-index)*.05
            e['renderOffset'] = offset
            feet = [r for p,r in zip(library[e['modelId']]['parts'],rectangles(e,library,variants,False))
                    if p['label']=='Cutout backing' and vector(p['min'])[2]==0]
            seat = e.get('elevation',0)+offset[2]
            for host in hosts[key]:
                if host['prototype']=='RMCCrateBase' and allocation[host['id']]>allocation[e['id']]:
                    continue
                for rect in rectangles(host,library,variants,False):
                    if rect[-1]>seat and any(overlap(foot,rect) for foot in feet):
                        seat = rect[-1]
                        e['displayTargetSupport'] = host['id']
            offset[2] = round(seat-e.get('elevation',0),6)
