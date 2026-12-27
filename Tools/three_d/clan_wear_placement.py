"""Mount the loose layers saved at the same pivot as a guardian or temple wall."""
from collections import defaultdict
from cut_flower_placement import source_order
from placement import map_allocation_order, vector

PREFIX = 'CMU3DMapClanWear'
ROBOT = 'CMU3DMapShowcaseRobot'
WALL = 'CMU3DSandstoneTempleRunedStructuralWall'
MASK = PREFIX + 'CMUYautjaMaskPred01Ebony'
KIT = {MASK, PREFIX + 'CMUYautjaHeavyClanArmor', PREFIX + 'CMUYautjaClanGreaves2'}


def clear_poncho(instances, records):
    # One pixel clears the rack's raised wire loops on both shoulders.
    def pivot(e):
        return records[e['id']]['components']['Transform'].get('parent'),tuple(e['position'])
    racks = {pivot(e) for e in instances if e.get('modelId')=='CMU3DMapStationRack' and
             e.get('matchKind')=='exact' and abs(e.get('renderYaw',e['yaw'])) < .0001}
    for e in instances:
        if (e.get('modelId')==PREFIX+'CMUYautjaCapePoncho' and e.get('matchKind')=='exact' and
                abs(e.get('renderYaw',e['yaw'])) < .0001 and pivot(e) in racks):
            x,y,z = e.get('renderOffset',(0,0,0))
            e['renderOffset'] = [x+1/32,y,z]


def apply(instances, library, variants, records, defaults):
    groups = defaultdict(list)
    for item in instances:
        if (item.get('modelId') in KIT | {ROBOT,WALL} and item.get('matchKind') == 'exact' and
                abs(item.get('renderYaw',item['yaw'])) < .0001):
            transform = records[item['id']]['components']['Transform']
            groups[transform.get('parent'),tuple(item['position'])].append(item)

    allocation = map_allocation_order(records,{e['id'] for group in groups.values() for e in group})

    def order(e):
        sprite = defaults[e['prototype']]['Sprite']
        return (*source_order(e,sprite)[:-1],allocation[e['id']])

    def parts(e):
        return variants.get(e.get('geometryKey'),library[e['modelId']]['parts'])

    for group in groups.values():
        hosts = [e for e in group if e['modelId'] in (ROBOT,WALL)]
        if len(hosts)!=1 or len(group)==1:
            continue
        host = hosts[0]
        guardian = host['modelId']==ROBOT
        gear = [e for e in group if e['modelId'] in KIT and (guardian or e['modelId']==MASK)]
        # Mobs draw above Items, and Items above Walls. The guardian's
        # authored 32px print spans .75 tiles horizontally and one vertically.
        scale,center = (.75,.5) if guardian else (1.,1.5)
        direction = 1 if guardian else -1
        backing = [(vector(p['min']),vector(p['max']),host['id']) for p in parts(host)]
        for e in sorted(gear,key=order,reverse=guardian):
            mounted = []
            seat = None
            for p in parts(e):
                x,y,z = vector(p['min'])
                u,v,w = vector(p['max'])
                low = [x*scale,z*.5,y+center]
                high = [u*scale,w*.5,v+center]
                mounted.append(dict(p,min=low,max=high,surfaceAxis='XZ'))
                for a,b,uid in backing:
                    if all(min(high[k],b[k])-max(low[k],a[k])>.00001 for k in (0,2)):
                        edge = b[1] if guardian else -a[1]
                        if seat is None or edge > seat[0]:
                            seat = edge,uid
            if seat is None:
                continue
            depth,support = seat
            for p in mounted:
                lo,hi = p['min'],p['max']
                lo[1],hi[1] = sorted(direction*(depth+.002+n) for n in (lo[1],hi[1]))
                backing.append((lo,hi,e['id']))
            key = f"{e['modelId']}:mounted:{host['modelId']}:{depth:.8f}"
            variants[key] = mounted
            e.update(geometryKey=key,renderOffset=list(host.get('renderOffset',(0,0,0))),
                     support=dict(entity=support,method='guardian backing' if guardian else 'temple wall',
                                  depth=direction*depth))
