"""Resolve authored surface attachments without changing saved gameplay coordinates."""
from __future__ import annotations

import math
from collections import defaultdict
from wooden_cabinet_states import CRATES


def vector(value):
    return tuple(float(v) for v in (value.split(',') if isinstance(value, str) else value))


def map_allocation_order(records, participants):
    # EntityDeserializer allocates by resolved prototype group, in file order
    # both between groups and within each group (also after migrations).
    first = {}
    order = {}
    for index, (uid, record) in enumerate(records.items()):
        group = first.setdefault(record['prototype'], index)
        if uid in participants:
            order[uid] = (group, index)
    return order


def surface(model):
    label = model.get('supportSurface')
    if not label or model.get('supportSurfaces'):
        return None
    return part_surface(model, label)


def part_surface(model, label):
    parts = [part for part in model.get('parts', []) if label and part.get('label') == label]
    if len(parts) != 1 or parts[0].get('shape', 'Box') != 'Box' or parts[0].get('yaw', 0) or parts[0].get('pitch', 0):
        return None
    low, high = vector(parts[0]['min']), vector(parts[0]['max'])
    if len(low) != 3 or len(high) != 3 or high[2] <= 0 or any(
            not math.isfinite(a) or not math.isfinite(b) or a >= b for a, b in zip(low, high)):
        return None
    return low, high


def surfaces(model):
    if model.get('id') in CRATES:
        well = part_surface(model, 'Exposed well floor')
        if not well:
            return []
        return [well, *(rim for label in ('Front lip', 'Back lip', 'Left side', 'Right side')
                        if (rim := part_surface(model, label)))]
    corners = model.get('cornerSupportRects')
    if corners:
        result = []
        for part in model['parts'][:4]:
            low_z, high_z = vector(part['min'])[2], vector(part['max'])[2]
            for rect in corners.get(part.get('surface'), []):
                left, bottom, right, top = vector(rect)
                result.append(((left, bottom, low_z), (right, top, high_z)))
        return result
    labels = model.get('supportSurfaces', [])
    if not labels:
        bounds = surface(model)
        return [bounds] if bounds else []
    if (not isinstance(labels, list) or model.get('supportSurface') or model.get('connectToNeighbours') or
            any(not isinstance(label, str) or not label for label in labels) or len(set(labels)) != len(labels)):
        return []
    bounds = [part_surface(model, label) for label in labels]
    return bounds if all(bound is not None for bound in bounds) else []


def billboard_support(entity, records):
    """Align the upper rail with a known overhead beam in the same grid."""
    if not records or entity.get('matchKind') != 'exact':
        return None
    source = entity['prototype']
    tr = records[entity['id']]['components']['Transform']
    if tr.get('anchored') is False:
        return None
    local = float(str(tr.get('rot',0)).split()[0])
    name = source.removeprefix('RMCOverheadBillboard')
    dx = shift = lift = 0
    if name in ('Bigger4','4E') and abs(local-math.pi/2)<1e-5:
        beam,dx,shift = 'RMCOverheadLatticeVertical3',-1,1.
    elif name == 'Wallmount20' and abs(local+math.pi/2)<1e-5:
        beam,shift,lift = 'RMCOverheadLatticeVertical3A',.27,.12
    elif name in ('Bigger4','3C') and abs(local)<1e-5:
        beam,lift = 'RMCOverheadLatticeHorizontal6C',.02
    else:
        return None
    x,y = vector(tr.get('pos',[0,0]))
    for rec in records.values():
        if rec['prototype'] != beam:
            continue
        other = rec['components'].get('Transform',{})
        if other.get('parent') != tr.get('parent') or other.get('anchored') is False:
            continue
        if math.dist(vector(other.get('pos',[0,0])),(x+dx,y))<1e-5:
            angle = entity['yaw']
            return [-shift*math.sin(angle),shift*math.cos(angle),lift]
    return None


def resolve_placements(instances, models, geometry_variants=None, *, records=None):
    """Exact mapped surfaces only. Never invent a table or borrow one from another floor."""
    from cash_vendor_contact import FLOOR_PROPS, floor_prop_offset
    from hunter_rack_placement import SHUTTLE_DECK
    library = {model['id']: model for model in models}
    cells = defaultdict(list)
    vendors = defaultdict(list)
    shuttle_decks = {}
    # CMU14 - saved material artwork
    runed_wall = 'CMU3DSandstoneTempleRunedStructuralWall'
    hides = ('CMU3DMapHideCat','CMU3DMapHideAlien')
    hide_support = records is not None and any(e.get('modelId') in hides for e in instances)
    shiva_wall = 'CMU3DShivaFabStructuralWall'
    ribbed_wall = 'CMU3DHybrisaRibbedWall'
    black_vest = 'CMU3DMapRMCHazardVestBlack'
    roll_support = records is not None and any((e.get('modelId') or '').startswith('CMU3DMapKevlonRoll')
                                              for e in instances)
    vest_support = records is not None and any(e.get('modelId') == black_vest for e in instances)
    def horizontal_position(entity):
        offset = entity.get('renderOffset', [0, 0])
        return entity['position'][0] + offset[0], entity['position'][1] + offset[1]

    for entity in instances:
        entity.pop('renderOffset', None)
        entity.pop('support', None)
        entity.pop('floorCladding', None)
        model = library.get(entity.get('modelId'), {})
        if records is not None and entity.get('prototype')==SHUTTLE_DECK and entity.get('matchKind')=='exact':
            transform=records[entity['id']]['components']['Transform']
            if transform.get('anchored') is not False:
                shuttle_decks[transform.get('parent'),tuple(entity['position'])]=entity['id']
        ground = vector(model.get('groundOffset', [0, 0]))
        if model.get('rotateGroundOffset'):
            # The source pivot uses world yaw before directional art selection or sprite rotation.
            angle = entity.get('groundOffsetYaw', entity['yaw'])
            c, s = math.cos(angle), math.sin(angle)
            ground = (ground[0]*c - ground[1]*s, ground[0]*s + ground[1]*c)
        offset = list(entity.get('layoutOffset', [0, 0, 0]))
        if model.get('id','').startswith('CMU3DPrintedRMCOverheadBillboard'):
            if extra := billboard_support(entity,records):
                offset = [a+b for a,b in zip(offset,extra)]
        offset[0] += ground[0]
        offset[1] += ground[1]
        if shift := entity.get('materialOffset') or entity.get('apcSpriteOffset'):
            offset[0] += shift[0]
            offset[1] += shift[1]
        if any(offset):
            entity['renderOffset'] = offset
        parts = (geometry_variants or {}).get(entity.get('geometryKey'), model.get('parts', []))
        if entity.get('matchKind') != 'exact':
            continue
        x, y = horizontal_position(entity)
        z = entity['position'][2]
        yaw = entity.get('renderYaw', entity['yaw'])
        if model['id']=='CMU3DMapCashSnackVendor' and 'cashVendorContactGrid' in entity:
            vendors[z,entity['cashVendorContactGrid']].append((x,y,parts,yaw))
        c, s = math.cos(yaw), math.sin(yaw)
        support_faces = surfaces({**model, 'parts': parts})
        # CMU14 - use the closed safe's top for the centered research laptop.
        if model['id'] == 'CMU3DSecureSafe':
            if top := part_surface({**model, 'parts': parts}, 'safe top'):
                support_faces.append(top)
        if model['id'] == 'CMU3DMapCMChairComfyBeige':
            # Both discarded bars centered on swivel seats sit on their upholstery.
            if pad := part_surface({**model, 'parts': parts}, 'Seat pad fabric or finish'):
                support_faces.append(pad)
        # CMU14 prior: if roll_support and model['id'] == shiva_wall:
        if (roll_support and model['id'] == shiva_wall) or (hide_support and model['id'] == runed_wall):
            support_faces.extend((vector(p['min']), vector(p['max'])) for p in parts
                                 if p['label'].endswith(' connected crown'))
        if vest_support and model['id'] == ribbed_wall:
            support_faces.extend((vector(p['min']), vector(p['max'])) for p in parts
                                 if p['label'] == 'department wall top cap')
        for low, high in support_faces:
            corners = [(x + u*c-v*s, y + u*s+v*c) for u in (low[0], high[0]) for v in (low[1], high[1])]
            for cx in range(math.floor(min(p[0] for p in corners)), math.floor(max(p[0] for p in corners)) + 1):
                for cy in range(math.floor(min(p[1] for p in corners)), math.floor(max(p[1] for p in corners)) + 1):
                    cells[(cx, cy, z)].append((entity, low, high))
    attached = missing = 0
    mounted_surfaces = unstable_mounts = 0
    def support_at(entity, model, x, y, allow_probe=True):
        z = entity['position'][2]
        choices = []
        radius=0.
        if model['id'] in ('CMU3DRMCDrinkGlass','CMU3DMapPaperCup') and entity.get('materialOffset'):
            for part in (geometry_variants or {}).get(entity.get('geometryKey'),model['parts']):
                if part.get('label') in ('heavy glass foot','Pressed paper base') and part.get('shape')=='CylinderZ' and not part.get('pitch'):
                    a,b=vector(part['min']),vector(part['max'])
                    if a[2]==0 and a[0]==-b[0] and a[1]==-b[1]:
                        # Inscribed disk of the exported 16-sided glass foot.
                        radius=min(b[:2])*math.cos(math.pi/16)
        nearby=cells[(math.floor(x),math.floor(y),z)]
        contact = None
        # CMU14 - test the marked foot of an overhanging display against the counter.
        if allow_probe and model['id'].startswith('CMU3DHunterShelfCounter'):
            foot = part_surface(model, 'Counter contact')
            if foot and foot[0][2] == 0:
                dx, dy = ((a+b)/2 for a,b in zip(foot[0][:2],foot[1][:2]))
                yaw = entity.get('renderYaw', entity['yaw'])
                c, s = math.cos(yaw), math.sin(yaw)
                contact = x+c*dx-s*dy, y+s*dx+c*dy
        if allow_probe and model['id'] == 'CMU3DPlanetTowercapLog':
            from support_probe import probe
            if (point := probe(model)) is not None:
                yaw = entity.get('renderYaw', entity['yaw'])
                c,s = math.cos(yaw),math.sin(yaw)
                contact = x+c*point[0]-s*point[1], y+s*point[0]+c*point[1]
                contact_cell = math.floor(contact[0]), math.floor(contact[1]), z
                if contact_cell != (math.floor(x),math.floor(y),z):
                    nearby = nearby + cells[contact_cell]
        if radius:
            nearby=[item for cx in range(math.floor(x-radius),math.floor(x+radius)+1)
                    for cy in range(math.floor(y-radius),math.floor(y+radius)+1) for item in cells[(cx,cy,z)]]
        for support, low, high in nearby:
            # CMU14 - other objects keep their original support rules.
            if support.get('modelId') == 'CMU3DSecureSafe' and (
                    model['id'] != 'CMU3DMapResearchLaptop' or horizontal_position(support) != (x, y) or
                    records is not None and records[support['id']]['components']['Transform'].get('parent') !=
                    records[entity['id']]['components']['Transform'].get('parent')):
                continue
            if support.get('modelId') == 'CMU3DMapCMChairComfyBeige' and (
                    model['id'] != 'CMU3DPlanetTrashEatBar' or horizontal_position(support) != (x, y)):
                continue
            if support['id'] == entity['id']:
                continue
            # CMU14 prior: if support.get('modelId') in (shiva_wall, ribbed_wall):
            if support.get('modelId') in (shiva_wall, ribbed_wall, runed_wall):
                accepts_crown = (model['id'].startswith('CMU3DMapKevlonRoll') if support['modelId'] == shiva_wall
                                 else model['id'] in hides if support['modelId'] == runed_wall
                                 else model['id'] == black_vest)
                if not accepts_crown or records is None or (
                        records[support['id']]['components']['Transform'].get('parent') !=
                        records[entity['id']]['components']['Transform'].get('parent')):
                    continue
            sx, sy = horizontal_position(support)
            dx, dy = x - sx, y - sy
            yaw = support.get('renderYaw', support['yaw'])
            c, s = math.cos(yaw), math.sin(yaw)
            u, v = c*dx+s*dy, -s*dx+c*dy
            centered=low[0]<=u<=high[0] and low[1]<=v<=high[1]
            if contact is not None and not centered:
                px,py = contact[0]-sx,contact[1]-sy
                centered = low[0]<=c*px+s*py<=high[0] and low[1]<=-s*px+c*py<=high[1]
            if high[2]>0 and (centered or radius and math.hypot(max(low[0]-u,u-high[0],0),max(low[1]-v,v-high[1],0))<radius):
                choices.append((not centered,dx*dx+dy*dy, support['id'], -high[2]))
        if choices:
            by_foot, _, uid, negative_height = min(choices)
            height = -negative_height
            from build_models import part_bounds
            minimum = min(part_bounds(part)[0][2] for part in model['parts'])
            return round(height - minimum + .002, 6), {'entity': uid, 'height': height, 'method': 'glass foot contact' if by_foot else 'authored surface footprint'}
        if allow_probe and model.get('supportProbePart'):
            from support_probe import probe
            point = probe(model)
            if point is not None:
                yaw = entity.get('renderYaw', entity['yaw'])
                c, s = math.cos(yaw), math.sin(yaw)
                height, support = support_at(entity, model, x+c*point[0]-s*point[1], y+s*point[0]+c*point[1], False)
                if support:
                    support = {**support, 'method': 'authored bottom contact', 'part': model['supportProbePart']}
                return height, support
        return 0, None

    for entity in instances:
        walls = entity.pop('_surfaceMountWalls', [])
        model = library.get(entity.get('modelId'), {})
        if model.get('placement') != 'surface':
            continue
        x, y = horizontal_position(entity)
        height, support = support_at(entity, model, x, y)
        if not support and shuttle_decks and model['id'].startswith(('CMU3DHunterShuttleCargoDisplay', 'CMU3DHunterShuttleFlightConsole', 'CMU3DHunterShuttleLockdown', 'CMU3DHunterShuttleHealth')):
            parent=records[entity['id']]['components']['Transform'].get('parent')
            center=tuple(entity['position'])
            if model['id']=='CMU3DHunterShuttleLockdown':
                center=(math.floor(x)+.5,math.floor(y)+.5,*center[2:])
            deck=shuttle_decks.get((parent,center))
            if deck is not None:
                height=.012
                support={'entity':deck,'height':height,'method':'Hunter shuttle deck overlay'}
        if (not support and model['id'] in FLOOR_PROPS and entity.get('matchKind')=='exact'
                and 'cashVendorContactGrid' in entity):
            shifts = [shift for vx,vy,parts,angle in vendors[entity['position'][2],entity['cashVendorContactGrid']]
                      if (shift:=floor_prop_offset(model['parts'],entity.get('renderYaw',entity['yaw']),
                                               parts,angle,(x-vx,y-vy)))]
            if len(shifts)==1:
                dx,dy = shifts[0]
                if not support_at(entity,model,x+dx,y+dy)[1]:
                    offset = entity.get('renderOffset',[0,0,0])
                    entity['renderOffset'] = [round(offset[0]+dx,6),round(offset[1]+dy,6),height]
        correction = [0, 0, 0]
        mounted_wall = None
        if walls:
            # Directional terminal artwork cancels entity yaw. The rear edge still follows its saved facing.
            part_turn = round(model['yawOffset']/90) if model['id'].startswith('CMU3DMapAIDesk') else 0
            from layout import back_wall_mount_offset
            for attempt in range(4):
                candidates = []
                for wall in walls:
                    delta = back_wall_mount_offset(model['parts'], entity.get('renderYaw', entity['yaw']),
                        library[wall['modelId']]['parts'], wall['yaw'], wall['delta'], height_offset=height, part_turn=part_turn)
                    if delta is not None:
                        candidates.append((math.hypot(*delta[:2]), wall['id'], delta))
                _, mounted_wall, correction = max(candidates) if candidates else (0, None, [0, 0, 0])
                next_height, support = support_at(entity, model, x + correction[0], y + correction[1])
                if abs(next_height - height) <= 1e-5:
                    height = next_height
                    break
                height = next_height
            else:
                # A height/footprint cycle has no stable mount. Keep the original source fallback.
                entity.update(baseModelId=entity['modelId'], modelId=None, matchKind='unmapped',
                    unsupportedState='Surface rear-wall placement did not converge')
                entity.pop('geometryKey', None)
                entity.pop('renderOffset', None)
                unstable_mounts += 1
                continue
            if mounted_wall is not None:
                base = entity.get('layoutOffset', [0, 0, 0])
                entity.update(layoutOffset=[round(base[i] + correction[i], 6) for i in range(3)],
                    backWallMount=mounted_wall, layoutAlignment='rear clearance at supported height')
                mounted_surfaces += 1
        horizontal = entity.get('renderOffset', [0, 0])[:2]
        if support or walls and (any(correction) or height):
            entity['renderOffset'] = [round(horizontal[i] + correction[i], 6) for i in range(2)] + [height]
        if support:
            entity['support'] = support
            attached += 1
        else:
            missing += 1
    # CMU14 - use the saved prop contacts over grate bars.
    if records and any((e.get('modelId') or '').startswith('CMU3DShipHangar') for e in instances):
        from hangar_placement import fit
        fit(instances,library,records)
    from reagent_tank_placement import resolve as resolve_tank_cladding
    cladding = resolve_tank_cladding(instances, library, geometry_variants or {})
    result = {'surfacePropsPlaced': attached, 'surfacePropsWithoutSupport': missing}
    if any(model.get('placement') == 'surface' and model.get('backWallMountTargets') for model in models):
        result.update(surfaceRearWallsPlaced=mounted_surfaces, surfaceRearWallFallbacks=unstable_mounts)
    if any(model.get('reagentTankAppearance') for model in models):
        result['reagentTanksOnFloorCladding'] = cladding
    return result
