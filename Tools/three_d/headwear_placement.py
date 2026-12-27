# CMU14 - saved fixture artwork and contact validation.
"""Find stable positions for loose headwear and the desktop flag over the actual surrounding solids."""
from math import cos, sin, floor
from collections import defaultdict
from build_models import part_bounds
from cut_flower_placement import source_order
from placement import map_allocation_order

# CMU14 - preserve saved fixture clearances.
# CMU14 prior: PREFIX = ('CMU3DMapHeadwear', 'CMU3DMapUSMCDeskFlag')
PREFIX = ('CMU3DMapHeadwear', 'CMU3DMapUSMCDeskFlag', 'CMU3DMapTravelKit')
SEATS = {'CMU3DFoldingChair','CMU3DWoodCouchEnd','CMU3DOfficeChairDark','CMU3DMapCMChairComfyDelta'}
UNSTABLE = {'CMU3DPen', 'CMU3DMaterialLeisureRollingPinCloud', 'CMU3DMapSundryCMMetalFlask',
            'CMU3DTakeawayCoffee', 'CMU3DMapDrinkMugBlack'}
OFFSETS = sorted((i*i+j*j,i,j) for i in range(-26,27) for j in range(-26,27) if i*i+j*j<=676)


# CMU14 - preserve saved fixture clearances.
# CMU14 prior: def choose(hat, nearby, height, rigid=False):
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: def choose(hat, nearby, height, rigid=False, flat=False):
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: def choose(hat, nearby, height, rigid=False, flat=False, pouch=False, device=False):
# CMU14 - preserve saved fixture clearances.
# CMU14 prior: def choose(hat, nearby, height, rigid=False, flat=False, pouch=False, device=False, medal=False):
def choose(hat, nearby, height, rigid=False, flat=False, pouch=False, device=False, medal=False, margin=.019):
    # Coordinates are relative to the entity pivot. The upper contact must
    # carry the center of the crown, even if the bill overhangs the support.
    l = min(v[0] for v in hat)
    b = min(v[1] for v in hat)
    r = max(v[2] for v in hat)
    t = max(v[3] for v in hat)

    foot = [p for p in hat if p[4]<=height+.00001] if rigid else hat
    weight = [(u-x)*(v-y)*(h-z) for x,y,u,v,z,h in foot]
    cx = sum((p[0]+p[2])*w for p,w in zip(foot,weight))/(2*sum(weight))
    cy = sum((p[1]+p[3])*w for p,w in zip(foot,weight))/(2*sum(weight))
    # CMU14 - preserve saved fixture clearances.
    # Flexible packets can follow plank seams but cannot balance on cutlery or drinks.
    # CMU14 - a loose item can fit under overhanging scenery on a grass tile.
    grass = []
    solids = []
    seat = False
    for model,boxes in nearby:
        if model in SEATS and height==0 and any(x<cx+.14 and u>cx-.14 and y<cy+.14 and v>cy-.14 for x,y,u,v,z,h in boxes):
            seat = True
        for x,y,u,v,z,h in boxes:
            if z<1.7 and h>height-.003 and x<r+.82 and u>l-.82 and y<t+.82 and v>b-.82:
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: solids.append((x,y,u,v,z,h,model in UNSTABLE or model.startswith("CMU3DField")))
                # CMU14 - retain the ground layer independently of overhead boxes.
                if height == 0 and not rigid and model.startswith("CMU3DPlanetSavedStrataGrass"):
                    grass.append((x,y,u,v,h))
                narrow = pouch and model in {"CMU3DWeyaWaterBottle", "CMU3DBeerLiteCan", "CMU3DRMCFork"}
                # CMU14 - preserve saved fixture clearances.
                # CMU14 prior: solids.append((x,y,u,v,z,h,narrow or model in UNSTABLE or model.startswith("CMU3DField")))
                # The cup opening and flower cutouts do not provide a flat seat for a medal.
                obstruction = medal and model in ('CMU3DPlanetFoodPoppy', 'CMU3DPlanetRMCHorizonFlower',
                                             # CMU14 - include the current memorial plinth when placing medals.
                                             # CMU14 prior: 'CMU3DMapStationDrinkDrinkGoldenCup','CMU3DCMMemorialMaintainersDecorFinalCloud')
                                             # CMU14 - leaves in the flower vase cannot support a medal.
                                             # CMU14 prior: 'CMU3DMapStationDrinkDrinkGoldenCup','CMU3DCMMemorialMaintainersDecorFinalCloud', 'CMU3DPlanetMemorialFlowerEdge')
                                             'CMU3DMapStationDrinkDrinkGoldenCup','CMU3DCMMemorialMaintainersDecorFinalCloud', 'CMU3DPlanetMemorialFlowerEdge',
                                             'CMU3DPlanetRMCFlowerVase')
                solids.append((x,y,u,v,z,h,obstruction or narrow or model in UNSTABLE or model.startswith("CMU3DField")))
    # CMU14 - check the entire item at ground height before using higher supports.
    if not seat and any(x<cx<u and y<cy<v for x,y,u,v,h in grass):
        for _,i,j in OFFSETS:
            dx,dy = i/32,j/32
            floor = max((h for x,y,u,v,h in grass if x<cx+dx-.019 and u>cx+dx+.019 and
                         y<cy+dy-.019 and v>cy+dy+.019), default=None)
            if floor is None:
                continue
            dz = round(floor+.002,6)
            if not any(x<c+dx-.00001 and u>a+dx+.00001 and y<d+dy-.00001 and v>g+dy+.00001
                       and z<high+dz-.00001 and h>low+dz+.00001
                       for x,y,u,v,z,h,_ in solids if h>dz+.00001
                       for a,g,c,d,low,high in hat):
                return dx,dy,dz,[0]*len(hat)
    solids.sort(key=lambda p:-p[5])
    for _,i,j in OFFSETS:
        dx,dy = i/32,j/32
        # CMU14 - preserve saved fixture clearances.
        contact = 0
        roof = landing = 0
        stable = height==0 and not seat
        for x,y,u,v,z,h,unstable in solids:
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: if h<roof-.012:break
            if h<roof-(.00001 if flat else .012):break
            if x>=r+dx-.00001 or u<=l+dx+.00001 or y>=t+dy-.00001 or v<=b+dy+.00001:continue

            if not any(x<c+dx-.00001 and u>a+dx+.00001 and y<d+dy-.00001 and v>g+dy+.00001
                       for a,g,c,d,z0,z1 in hat if not rigid or h<=height+.00001 and z0<=height+.00001 or z0<h-.00001 and z1>z+.00001):continue
            if rigid and h>height+.00001 or h>1.8 or seat and h>.8:
                stable=False
                break
            if h>roof+.00001:
                roof=h
                stable=False
            # CMU14 - preserve saved fixture clearances.
            if device and not unstable:
                # CMU14 - account for the saved cash stack and its draw order.
                # CMU14 prior: # A key's rigid base can span several separate strips of the same height.
                # A note or key can bridge several strips of the same height.
                for a,g,c,d,low,_ in hat:
                    if low>height+.00001:
                        continue
                    left,right=max(a,x-dx),min(c,u-dx)
                    bottom,upper=max(g,y-dy),min(d,v-dy)
                    if left+.008>right or bottom+.008>upper:
                        continue
                    if left<cx-.019:
                        if bottom<cy-.019: contact |= 1
                        if upper>cy+.019: contact |= 2
                    if right>cx+.019:
                        if bottom<cy-.019: contact |= 4
                        if upper>cy+.019: contact |= 8
                if contact == 15:
                    stable=True
                    landing=h
                    break
                continue
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: if not unstable and x<cx+dx-.019 and u>cx+dx+.019 and y<cy+dy-.019 and v>cy+dy+.019:
            if not unstable and x<cx+dx-margin and u>cx+dx+margin and y<cy+dy-margin and v>cy+dy+margin:
                stable=True
                landing=h
                break
        if stable and roof>=height-.003 and (not seat or roof>.25):
            lift = []
            for a,g,c,d,_,_ in hat:
                top = landing
                for x,y,u,v,z,h,unstable in solids:
                    if h<=top+.00001:break
                    if h>roof+.00001:continue
                    if x<c+dx-.00001 and u>a+dx+.00001 and y<d+dy-.00001 and v>g+dy+.00001:
                        top=h
                lift.append(round(top-landing,6))
            return dx,dy,round(landing+.002,6) if landing else 0,lift
    return None


def apply(instances, library, variants, records, defaults):
    # CMU14 - account for the saved cash stack and its draw order.
    # CMU14 prior: hats=[e for e in instances if (e.get('modelId') or '').startswith(PREFIX) and e.get('matchKind')=='exact']
    hats = [e for e in instances if e.get('matchKind') == 'exact' and
            ((e.get('modelId') or '').startswith(PREFIX) or e.get('modelId') == 'CMU3DRMCSpaceCash100')]
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: if not hats:return
    workshop = any(e.get('modelId') == 'CMU3DSoroPrisonTable' for e in instances)
    # CMU14 - preserve saved fixture clearances.
    # Same-grid tool and battery seats clear adjacent loose items and table details.
    layouts = {'CMU3DSteelTable': {'CMU3DReduxRMCPowerCellHigh': (-10/32,10/32),
                                  'CMU3DMapHeadwearRMCPowerCellHyperEmpty': (-1/32,-5.5/32)},
               'CMU3DPrisonTable': {'CMU3DHandCMWelderCloud': (9/32,-4/32),
                                    'CMU3DMapHeadwearCMFireExtinguisherPortable': (-10/32,3/32)}}
    for table, seats in layouts.items():
        if not any(e.get('modelId') in seats for e in instances):
            continue
        groups = defaultdict(list)
        for e in instances:
            model = e.get('modelId')
            if e.get('matchKind') != 'exact' or model not in seats and model != table:
                continue
            if model in seats and cos(e.get('renderYaw',e['yaw'])) < .99999999:
                continue
            groups[records[e['id']]['components']['Transform'].get('parent'),tuple(e['position'])].append(e)
        fitted = set()
        for group in groups.values():
            names = [e['modelId'] for e in group]
            if table not in names or len(names)!=len(set(names)):
                continue
            host = next(e for e in group if e['modelId']==table)
            for e in group:
                if e is host:
                    continue
                e['renderOffset'] = [*seats[e['modelId']], .862]
                e['support'] = dict(entity=host['id'],height=.86,method='workbench seat')
                fitted.add(e['id'])
        hats = [e for e in hats if e['id'] not in fitted]
    if not hats and not workshop:return
    order=map_allocation_order(records,{e['id'] for e in hats})
    def key(e):
        return (*source_order(e,defaults[e['prototype']]['Sprite'])[:-1],order[e['id']])
    def cell(e):
        x,y,z=e['position']
        return records[e['id']]['components']['Transform'].get('parent'),z,floor(x),floor(y)
    # CMU14 - preserve saved fixture clearances.
    # The four types occupy distinct places on the riveted workshop table.
    # Keep the front edge free of the wall and the back clear of the open lid.
    bench = 'CMU3DSoroPrisonTable'
    locations = {
        'CMU3DMapTravelKitRMCToolboxEmergency': (-.195, -.274),
        'CMU3DUtilityRMCToolboxElectricalCloud': (-.195, .18),
        'CMU3DUtilityRMCToolboxMechanicalCloud': (.42, -.178),
        'CMU3DGreenMechanicalToolbox': (.42, .18),
    }
    if workshop:
        worktops = defaultdict(dict)
        for e in instances:
            model = e.get('modelId')
            if (model != bench and model not in locations) or e.get('matchKind') != 'exact':
                continue
            if model != bench and cos(e.get('renderYaw', e['yaw'])) < .99999999:
                continue
            group = worktops[cell(e)]
            group[model] = e if model not in group else None
        for group in worktops.values():
            table = group.get(bench)
            if not table or None in group.values():
                continue
            for model, entry in group.items():
                if model == bench:
                    continue
                dx,dy = locations[model]
                x,y,_ = entry['position']
                entry['renderOffset'] = [table['position'][0]+dx-x, table['position'][1]+dy-y, .862]
                entry['support'] = dict(entity=table['id'],height=.86,method='toolbox on riveted table')
                order.pop(entry['id'], None)
        hats = [e for e in hats if e['id'] in order]
    # CMU14 - preserve saved fixture clearances.
    # The station rack has raised corner posts. The paper lip hangs
    # just beyond the shelf, leaving the sheet flat against the surface.
    if any(e['modelId'].startswith(PREFIX[2]) for e in hats):
        grouped = defaultdict(list)
        rack, roll, metal, camera, sheet = ('CMU3DMapStationRack','CMU3DMapTravelKitParcelWrap',
            'CMU3DMapCrateSheetPlasteel','CMU3DMapTravelKitTravelCamera','CMU3DPaperSheet')
        for e in instances:
            if (e.get('modelId') in (rack,roll,metal,camera,sheet) and e.get('matchKind')=='exact'
                    and abs(e.get('renderYaw',e['yaw']))<.0001):
                grouped[cell(e)[:2]+tuple(e['position'][:2])].append(e)
        placed = set()
        for group in grouped.values():
            names = [e['modelId'] for e in group]
            if rack not in names or not (roll in names or camera in names):
                continue
            host = next(e for e in group if e['modelId']==rack)
            actors = [e for e in group if e is not host]
            tie = map_allocation_order(records,{e['id'] for e in actors})
            actors.sort(key=lambda e:(*source_order(e,defaults[e['prototype']]['Sprite'])[:-1],tie[e['id']]))
            if roll in names and names.count(roll)<=2 and set(names)<={rack,roll,metal} and names.count(metal)<=1:
                height=.772
                for e in actors:
                    e['renderOffset']=[0,0,height]
                    e['support']=dict(entity=host['id'],height=height-.002,method='station rack parcel pile')
                    height+=.113 if e['modelId']==roll else .022
                    host=e
            elif camera in names and names.count(camera)==1 and set(names)<={rack,camera,sheet} and names.count(sheet)<=3 and actors[-1]['modelId']==camera:
                for i,e in enumerate(actors):
                    if e['modelId']==sheet:
                        e['renderOffset']=[0,-.0445,.768+.016*i]
                    else:
                        e['renderOffset']=[.04,-.07,.772] if i==0 else [-.03515625,-.1171875,.783+.016*(i-1)]
                    e['support']=dict(entity=host['id'],height=e['renderOffset'][2]-(.002 if e['modelId']==camera else -.002),method='station rack paper pile')
                    host=e
            else:
                continue
            placed.update(e['id'] for e in actors)
        hats=[e for e in hats if e['id'] not in placed]
        order={u:v for u,v in order.items() if u not in placed}
    # CMU14 - preserve saved fixture clearances.
    # Native SettleHeadwear sees the seated vase. For loose paper, preview
    # that same placement before the flower pass runs on the original scene.
    seated = {}
    if any(e['modelId'] == 'CMU3DMapHeadwearPaperScrap' for e in hats):
        from vase_placement import HOSTS, VASES, apply as seat_vases
        preview = [dict(v) for v in instances if v.get('modelId') in HOSTS or v.get('modelId') in VASES]
        seat_vases(preview, library, records)
        seated = {v['id']: v for v in preview if v['modelId'] in VASES}
    cells=defaultdict(list)
    for e in instances:
        if e.get('modelId') in library and e['id'] in records and e['id'] not in order:
            cells[cell(e)].append(e)

    def shape(e,x,y):
        ox,oy,oz=e.get('renderOffset',(0,0,0))
        dx,dy=e['position'][0]+ox-x,e['position'][1]+oy-y
        yaw=e.get('renderYaw',e['yaw'])
        c,s=cos(yaw),sin(yaw)
        for p in variants.get(e.get('geometryKey'),library[e['modelId']]['parts']):
            # CMU14 - preserve saved fixture clearances.
            # The heated log bed supports loose food throughout the fire cycle.
            if e['modelId'] == 'CMU3DMapBurningCampfire' and p['label'] == 'Flame':
                continue
            (l,b,z),(r,t,h)=part_bounds(p)
            xs=(c*l,c*r);ys=(-s*b,-s*t)
            us=(s*l,s*r);vs=(c*b,c*t)
            yield (min(xs)+min(ys)+dx,min(us)+min(vs)+dy,max(xs)+max(ys)+dx,max(us)+max(vs)+dy,z+oz,h+oz)
    for e in sorted(hats,key=key):
        parent,level,i,j=cell(e)
        x,y,_=e['position']
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: nearby=[(v['modelId'],list(shape(v,x,y))) for a in range(i-2,i+3)for b in range(j-2,j+3)
        # CMU14 prior: for v in cells.get((parent,level,a,b),()) if max(abs(v['position'][0]-x),abs(v['position'][1]-y))<1.4]
        medal = e["modelId"].startswith(PREFIX[0] + "RMCMedal")
        # The memorial plinth extends 1.5 tiles to the left of its anchor.
        span = 3 if medal else 2
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: nearby=[(v['modelId'],list(shape(v,x,y))) for a in range(i-span,i+span+1)for b in range(j-span,j+span+1)
        furniture = seated if e['modelId'] == 'CMU3DMapHeadwearPaperScrap' else {}
        nearby=[(v['modelId'],list(shape(furniture.get(v['id'],v),x,y))) for a in range(i-span,i+span+1)for b in range(j-span,j+span+1)
                for v in cells.get((parent,level,a,b),()) if max(abs(v['position'][0]-x),abs(v['position'][1]-y)) <
                # CMU14 - include the current memorial plinth when placing medals.
                # CMU14 prior: (2.6 if medal and v['modelId']=='CMU3DCMMemorialMaintainersDecorFinalCloud' else 1.4)]
                (2.6 if medal and v['modelId'] in ('CMU3DCMMemorialMaintainersDecorFinalCloud', 'CMU3DPlanetMemorialFlowerEdge') else 1.4)]
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: delta=choose(list(shape(e,x,y)),nearby,e.get('renderOffset',(0,0,0))[2],e['modelId']==PREFIX[1])
        # CMU14 - preserve saved fixture clearances.
        # CMU14 prior: delta=choose(list(shape(e,x,y)),nearby,e.get('renderOffset',(0,0,0))[2],e['modelId']==PREFIX[1],e['modelId'].startswith(PREFIX[2]))
        # CMU14 - account for the saved cash stack and its draw order.
        bill = e["modelId"] == "CMU3DRMCSpaceCash100"
        # The requisition desk pile is already fitted across its joined sections.
        if bill and any(model == 'CMU3DRequisitionDesk' for model, _ in nearby):
            cells[cell(e)].append(e)
            continue
        pouch = e["modelId"].startswith(PREFIX[2] + "CMMREComponent")
        # CMU14 - account for the saved cash stack and its draw order.
        # CMU14 prior: delta=choose(list(shape(e,x,y)),nearby,e.get('renderOffset',(0,0,0))[2],e['modelId']==PREFIX[1],e['modelId'].startswith(PREFIX[2]) and not pouch, pouch,
        # CMU14 prior: e["modelId"].startswith(PREFIX[2] + "RMCSynthResetKey"))
        # CMU14 - preserve saved fixture clearances.
        # Keep the cooked link centered over the top log as the fire flickers.
        link = e['modelId'] == 'CMU3DMapHeadwearFoodMeatSausageCooked'
        margin = .125 if link and any(m == 'CMU3DMapBurningCampfire' for m,_ in nearby) else .019
        delta = choose(list(shape(e,x,y)),nearby,e.get('renderOffset',(0,0,0))[2],
                     # CMU14 - preserve saved fixture clearances.
                     # CMU14 prior: e['modelId']==PREFIX[1], bill or e['modelId'].startswith(PREFIX[2]) and not pouch, pouch,
                     # CMU14 prior: bill or e["modelId"].startswith(PREFIX[2] + "RMCSynthResetKey"))
                     e['modelId']==PREFIX[1], bill or medal or e['modelId'].startswith(PREFIX[2]) and not pouch, pouch,
                     # CMU14 - preserve saved fixture clearances.
                     # CMU14 prior: bill or medal or e["modelId"].startswith(PREFIX[2] + "RMCSynthResetKey"), medal)
                     bill or medal or e["modelId"].startswith(PREFIX[2] + "RMCSynthResetKey"), medal, margin)
        if delta:
            e['renderOffset']=list(delta[:3])
            if any(delta[3]):
                from placement import vector
                parts=variants.get(e.get('geometryKey'),library[e['modelId']]['parts'])
                keyid=e['modelId']+':hem:'+str(e['id'])
                variants[keyid]=[dict(p,min=[*vector(p['min'])[:2],lift])for p,lift in zip(parts,delta[3])]
                e['geometryKey']=keyid
        cells[cell(e)].append(e)
