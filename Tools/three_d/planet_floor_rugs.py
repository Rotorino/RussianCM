"""Saved overrides and overlapping rubber mats in sprite draw order."""


def select_hide(instance, sprite, library):
    if (instance['prototype'] == 'RMCColourableRugRed' and
            sprite.get('sprite') == 'CMU14/HunterShip/obj/structures/props/ice_colony/Tiger_Rugs.rsi' and
            sprite.get('layers') == [{'state':'Bengal'}] and sprite.get('offset') == '0.5,0.5'):
        name = 'CMU3DPlanetFloorRugBengalSouth'
        if name in library:
            instance.update(modelId=name, candidateModelIds=[name], referenceState='Bengal')


def order_mats(instances, library):
    # Each 64 px sheet quadrant places a solid 23 x 47 or 47 x 23 mat in one corner.
    mats = []
    for item in instances:
        if item.get('prototype') != 'RMCColourableRugGrey' or item.get('matchKind') != 'exact':
            continue
        model = library.get(item.get('modelId'))
        if not model or not model['id'].startswith('CMU3DPlanetFloorRugGrey'):
            continue
        x,y,z = item['position']
        width,height = (47,23) if model['referenceDirection'] in (1,3) else (23,47)
        mats.append(((z,-y,item['id']), (x-1,y-1 if height==47 else y+1-height/32,
                                         x-1+width/32,y-1+height/32 if height==47 else y+1), item))
    mats.sort(key=lambda entry:entry[0])
    for index, ((level,_,_), (l,b,r,t), item) in enumerate(mats):
        for j in range(index):
            key, (ll,bb,rr,tt), _ = mats[j]
            if key[0] != level or l>=rr or ll>=r or b>=tt or bb>=t:
                continue
            target = item['modelId'].replace('RugGrey','RugGreyUpper')
            if target in library:
                item.update(modelId=target,candidateModelIds=[target])
            break


def support_edges(instances, library, stats):
    """Keep props spanning a rug edge above its highest contacted woven strip."""
    import math
    from build_models import part_bounds, vector
    from collections import defaultdict
    def horizontal_position(entity):
        offset = entity.get('renderOffset', [0, 0])
        return entity['position'][0] + offset[0], entity['position'][1] + offset[1]

    cells = defaultdict(list)
    for rug in instances:
        model = library.get(rug.get('modelId'))
        if not model or not model['id'].startswith('CMU3DPlanetFloorRug') or not model.get('supportSurfaces'):
            continue
        x,y = horizontal_position(rug)
        for part in model['parts']:
            l,b,_ = vector(part['min'])
            r,t,z = vector(part['max'])
            for i in range(math.floor(x+l)-1,math.floor(x+r)+2):
                for j in range(math.floor(y+b)-1,math.floor(y+t)+2):
                    cells[i,j,rug['position'][2]].append((x+l,y+b,x+r,y+t,z,rug['id']))
    if not cells:
        return
    for item in instances:
        model = library.get(item.get('modelId'))
        if not model or model.get('placement') != 'surface' or model.get('backWallMountTargets'):
            continue
        x,y = horizontal_position(item)
        near = cells.get((math.floor(x),math.floor(y),item['position'][2]))
        if not near:
            continue
        offset = item.get('renderOffset',[0,0,0])
        if offset[2] >= .022:
            continue
        yaw = item.get('renderYaw',item['yaw'])
        c,s = math.cos(yaw),math.sin(yaw)
        parts = [part_bounds(p) for p in model['parts']]
        bottom = min(lo[2] for lo,hi in parts)
        best = offset[2]
        support = None
        for l,b,r,t,z,uid in near:
            lift = round(z-bottom+.002,6)
            if lift <= best:
                continue
            for (u,v,lo),(w,h,hi) in parts:
                if lo+best > z:
                    continue
                dx = 2*x+c*(u+w)-s*(v+h)-l-r
                dy = 2*y+s*(u+w)+c*(v+h)-b-t
                if (abs(dx)<r-l+abs(c)*(w-u)+abs(s)*(h-v)-1e-6 and
                    abs(dy)<t-b+abs(c)*(h-v)+abs(s)*(w-u)-1e-6 and
                    abs(dx*c+dy*s)<w-u+abs(c)*(r-l)+abs(s)*(t-b)-1e-6 and
                    abs(-dx*s+dy*c)<h-v+abs(c)*(t-b)+abs(s)*(r-l)-1e-6):
                    support = dict(entity=uid,height=z,method='woven rug contact')
                    best = lift
                    break
        if support:
            if not item.get('support'):
                stats['surfacePropsPlaced'] += 1
                stats['surfacePropsWithoutSupport'] -= 1
            item.update(renderOffset=[offset[0],offset[1],best],support=support)
