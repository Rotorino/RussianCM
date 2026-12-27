"""Seat full-width shop counters beside the projecting frame of a reinforced Hybrisa wall."""
import math

from build_models import part_bounds


def apply(instances, library, variants, records):
    owners = {'AU14ShopkeeperVendor': [], 'RMCWallHybrisaReinforced': []}
    for entity in instances:
        if entity['prototype'] in owners and entity.get('matchKind') == 'exact':
            owners[entity['prototype']].append(entity)

    def bounds(entity, relative_yaw):
        model = library[entity['modelId']]
        parts = variants.get(entity.get('geometryKey'), model['parts'])
        for part in parts:
            low, high = part_bounds(part)
            c,s = math.cos(relative_yaw), math.sin(relative_yaw)
            points = [(x*c-y*s,x*s+y*c) for x in (low[0],high[0]) for y in (low[1],high[1])]
            yield ([min(p[j] for p in points) for j in range(2)]+[low[2]],
                   [max(p[j] for p in points) for j in range(2)]+[high[2]])

    banks = {}
    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')
    # Half-tile wall, .35 rear depth, .002 clearance. Only the saved .55 separation.
    for machine in instances:
        if (machine.get('modelId')!='CMU3DShipEquipmentVendor' or machine.get('matchKind')!='exact'
                or machine['prototype']!='CMVendorSEA'):
            continue
        x,y,z=machine['position']
        if any(wall['prototype']=='CMWallMetalAlmayer' and wall.get('matchKind')=='exact'
               and parent(wall)==parent(machine) and wall['position'][2]==z
               and abs(wall['position'][0]-x)<.0001 and abs(wall['position'][1]-y-.55)<.0001
               for wall in instances):
            ox,oy,oz=machine.get('renderOffset',(0,0,0))
            machine['renderOffset']=[ox,oy-.302,oz]

    for cabinet in owners['AU14ShopkeeperVendor']:
        yaw = cabinet.get('renderYaw', cabinet['yaw'])
        x, y, z = cabinet['position']
        c, s = math.cos(yaw), math.sin(yaw)
        bank = banks.setdefault((parent(cabinet),z,round(c,5),round(s,5),round(y*c-x*s,5)),[])
        adjustments = []
        for wall in owners['RMCWallHybrisaReinforced']:
            if parent(wall) != parent(cabinet):
                continue
            wx, wy, wz = wall['position']
            dx, dy = wx-x, wy-y
            along = dx*c + dy*s
            relative = wall.get('renderYaw', wall['yaw']) - yaw
            if wz != z or abs(abs(along)-1) > .0001 or abs(dy*c-dx*s) > .0001 or abs(math.sin(2*relative)) > .0001:
                continue
            candidates = [0.]
            for near,far in bounds(wall,relative):
                for low,high in bounds(cabinet,0):
                    if all(min(far[j],high[j]) > max(near[j],low[j])+1e-6 for j in (1,2)):
                        candidates.append(min(0,along+near[0]-high[0]) if along>0 else max(0,along+far[0]-low[0]))
            shift = max(candidates,key=abs)
            if 0 < abs(shift) <= 1/16:
                adjustments.append(shift)
        bank.append((x*c+y*s,cabinet,adjustments))
    for (_,_,c,s,_), bank in banks.items():
        line = []
        for entry in sorted(bank,key=lambda item:item[0]) + [None]:
            if line and (entry is None or abs(entry[0]-line[-1][0]-1)>.0001):
                shifts = [v for _,_,values in line for v in values]
                if shifts and min(shifts)*max(shifts)>0:
                    shift = max(shifts,key=abs)
                    for _, cabinet, _ in line:
                        ox, oy, oz = cabinet.get('renderOffset',(0,0,0))
                        cabinet['renderOffset'] = [ox+c*shift, oy+s*shift, oz]
                line.clear()
            if entry is not None:
                line.append(entry)
