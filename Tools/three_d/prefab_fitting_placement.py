"""Seat original prefab equipment on the actual structural solids under its foot."""
import math
from collections import defaultdict
from placement import vector

SUPPORTS = ('RMCWallPrefabOrange','RMCPrefabWhite','RMCPrefabOrange','RMCPrefabPink','RMCPrefabRed',
            'RMCContainer','RCMWallShiva','RMCWallStrata','CMWallSolarisHull','RMCStructureLattice',
            'RMCCommunicationsTowerProp','RMCPlatform','CMPlatform')


def rectangles(entity, library, variants, foot):
    model = library[entity['modelId']]
    ox,oy,oz = entity.get('renderOffset',(0,0,0))
    x,y,z = entity['position']
    yaw = entity.get('renderYaw',entity['yaw'])
    c,s = math.cos(yaw),math.sin(yaw)
    for part in variants.get(entity.get('geometryKey'),model['parts']):
        if part.get('pitch') or part.get('shape','Box')!='Box':
            continue
        if foot and part.get('label') not in ('Mounting foot','Module housing'):
            continue
        lo,hi = vector(part['min']), vector(part['max'])
        px,py = (lo[0]+hi[0])/2,(lo[1]+hi[1])/2
        angle = yaw+math.radians(part.get('yaw',0))
        yield (x+ox+px*c-py*s,y+oy+px*s+py*c,(hi[0]-lo[0])/2,(hi[1]-lo[1])/2,
               math.cos(angle),math.sin(angle),hi[2]+oz+entity.get('elevation',0))


def overlap(a,b):
    dx,dy = b[0]-a[0],b[1]-a[1]
    for nx,ny in ((a[4],a[5]),(-a[5],a[4]),(b[4],b[5]),(-b[5],b[4])):
        radius = sum(p[2]*abs(nx*p[4]+ny*p[5])+p[3]*abs(ny*p[4]-nx*p[5]) for p in (a,b))
        if abs(dx*nx+dy*ny) >= radius-.00001:
            return False
    return True


def apply(instances, library, variants, records):
    fittings = [e for e in instances if (e.get('modelId') or '').startswith('CMU3DFittingRMCPrefab') and e['matchKind']=='exact']
    if not fittings:
        return
    cells = defaultdict(list)
    def key(e):
        return records[e['id']]['components']['Transform'].get('parent'),e['position'][2]
    def footprint(rect):
        x,y,hw,hd,c,s,_ = rect
        rx,ry = hw*abs(c)+hd*abs(s),hw*abs(s)+hd*abs(c)
        return ((i,j) for i in range(math.floor(x-rx),math.floor(x+rx)+1)
                      for j in range(math.floor(y-ry),math.floor(y+ry)+1))
    feet = {e['id']:list(rectangles(e,library,variants,True)) for e in fittings}
    wanted = {(key(e),cell) for e in fittings for r in feet[e['id']] for cell in footprint(r)}
    for e in instances:
        if e['matchKind']!='exact' or not e['prototype'].startswith(SUPPORTS):
            continue
        for rect in rectangles(e,library,variants,False):
            for cell in footprint(rect):
                point = key(e),cell
                if point in wanted:
                    cells[point].append((e['id'],rect))
    for e in fittings:
        top = e.get('elevation',0)
        support = None
        for foot in feet[e['id']]:
            for cell in footprint(foot):
                for uid,rect in cells[key(e),cell]:
                    if rect[-1]>top and overlap(foot,rect):
                        top,support = rect[-1],uid
        if support is not None:
            offset = list(e.get('renderOffset',(0,0,0)))
            offset[2] = round(top-e.get('elevation',0),6)
            e.update(renderOffset=offset,prefabFittingSupport=support)
