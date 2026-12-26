"""Conform vine mats to the crowns and exposed faces of coincident opaque walls."""
import math

from collections import defaultdict
from placement import vector, map_allocation_order

WALLS = {"CMU3DPlanetTerrainCave", "CMU3DPlanetTerrainJungle", "CMU3DReinforcedStructuralWall",
         "CMU3DSandstoneTempleStructuralWall", "CMU3DSandstoneTempleRunedStructuralWall"}


def fit_vines(instances, library, records, variants):
    vines = [e for e in instances if e.get("modelId") and e.get("randomSpriteState")
             and e["prototype"] in ("CMVinesLight", "CMVinesHeavy")]
    if not vines:
        return

    def cell(entity):
        x,y,z = entity["position"]
        parent = records[entity["id"]]["components"]["Transform"].get("parent")
        return parent,z,round(x*1024),round(y*1024)

    steps = defaultdict(list)
    # CMU14 - keep vegetation below the vine layer.
    patch_hosts = defaultdict(list)
    crowns = {}
    beds = {}
    rails = {}
    ledges = {}
    doors = {}
    walls = {}
    for wall in instances:
        # CMU14 - keep vegetation below the vine layer.
        if wall.get("modelId") in PATCH_HOSTS and wall.get("matchKind") == "exact":
            patch_hosts[cell(wall)].append(wall)
        if wall.get("modelId") in VINE_CROWNS and wall.get("matchKind") == "exact":
            crowns[cell(wall)] = wall
        if wall.get("modelId") in BED_SUPPORTS and wall.get("matchKind") == "exact":
            beds[cell(wall)] = wall
        if wall.get("modelId") in RAILS and wall.get("matchKind") == "exact":
            rails[cell(wall)] = wall
        if wall.get("modelId") in TREAD_SUPPORTS and wall.get("matchKind") == "exact":
            steps[cell(wall)].append(wall)
        if wall.get("modelId") in ("CMU3DPlatformSandstoneWest", "CMU3DColonyPlatformRMCPlatformSandstoneCornerSmall"):
            ledges[cell(wall)] = wall
        if wall.get("modelId") == "CMU3DMaterialRMCSandstoneDoorClosed" and wall.get("matchKind") == "exact":
            doors[cell(wall)] = wall
        if wall.get("modelId") not in WALLS or wall.get("matchKind") != "exact":
            continue
        parts = variants.get(wall.get("geometryKey"),library[wall["modelId"]]["parts"])
        top = max(vector(p["max"])[2] for p in parts) + wall.get("renderOffset",[0,0,0])[2]
        key = cell(wall)
        walls[key] = max(top,walls.get(key,0))

    # Overdoors sprites share a 32px bounding box and their rotated mats have
    # cardinal yaw. Break coincident ties by the saved allocation sequence.
    order = map_allocation_order(records,{v["id"] for v in vines})
    groups = defaultdict(list)
    for vine in vines:
        groups[cell(vine)].append(vine)
    for key, group in groups.items():
        # CMU14 - keep ground vines around the trunk, including elevated wall mats.
        if key in crowns and len(group) == 1:
            vine = group[0]
            model = library[vine["modelId"]]
            if key in walls:
                fit_layer(vine, model, key, walls, 0, 1, vector(model["parts"][1]["max"])[2], variants)
            fit_crown(vine, model, crowns[key], variants)
            continue
        # CMU14 - keep vegetation below the vine layer.
        if (key in beds or key in patch_hosts) and key not in walls and key not in rails and key not in steps and key not in doors:
            group.sort(key=lambda v: order[v["id"]])
            ceiling = max(vector(library[v["modelId"]]["parts"][1]["max"])[2] for v in group)
            if len(group) > 1:
                for rank, vine in enumerate(group):
                    fit_layer(vine, library[vine["modelId"]], key, walls, rank, len(group), ceiling, variants)
            if key in beds:
                fit_bed(group, beds[key], library, variants)
            else:
                fit_patches(group, patch_hosts[key], library, variants)
            continue
        if key in rails and key not in walls:
            group.sort(key=lambda v: order[v["id"]])
            ceiling = max(vector(library[v["modelId"]]["parts"][1]["max"])[2] for v in group)
            for rank, vine in enumerate(group):
                model = library[vine["modelId"]]
                if len(group) > 1:
                    fit_layer(vine, model, key, walls, rank, len(group), ceiling, variants)
                fit_rail(vine, model, rails[key], library, variants)
            continue
        if key not in walls and len(group) == 1:
            if key in steps and group[0]["prototype"] == "CMVinesHeavy":
                vine = group[0]
                fit_treads(vine, library[vine["modelId"]], steps[key], library, variants)
            elif key in ledges:
                vine = group[0]
                fit_ledge(vine, library[vine["modelId"]], ledges[key], library, variants)
            elif key in doors:
                vine = group[0]
                fit_door(vine, library[vine["modelId"]], doors[key], library, variants)
            continue
        group.sort(key=lambda v: order[v["id"]])
        ceiling = max(vector(library[v["modelId"]]["parts"][1]["max"])[2] for v in group)
        for rank, vine in enumerate(group):
            fit_layer(vine,library[vine["modelId"]],key,walls,rank,len(group),ceiling,variants)


def fit_layer(vine, model, key, walls, rank, count, ceiling, variants):
    yaw = vine["renderYaw"]
    if abs(math.remainder(yaw,math.pi/2)) > 1e-5:
        return
    if model.get("referenceRsi") != "_RMC14/Objects/vines.rsi" or len(model["parts"]) != 2:
        return
    floor = vine.get("renderOffset",[0,0,0])[2]
    top = walls.get(key,floor)
    rise = max(0,top-floor)
    offset = rise + (.002 if rise else .012)
    step = (ceiling-.012)/count
    ground = model["parts"]
    scale = (step - (.002 if count>1 else 0))/(vector(ground[1]["max"])[2]-.012)

    def raised(bound):
        x,y,z = vector(bound)
        return [x,y,offset+rank*step+(z-.012)*scale]

    parts = [dict(p,min=raised(p["min"]),max=raised(p["max"])) for p in ground]
    exposed = 0
    if rise >= 1:
        parent,level,x,y = key
        c,s = round(math.cos(yaw)),round(math.sin(yaw))
        distance = .503+.005*rank
        for i,(dx,dy) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
            other = parent,level,x+1024*(c*dx-s*dy),y+1024*(s*dx+c*dy)
            if walls.get(other,0) >= top-1:
                continue
            exposed |= 1 << i
            cx,cy = distance*dx,distance*dy
            parts.append(dict(ground[0],label=f"Trailing vines {i}",surfaceAxis="XZ",yaw=i*90,
                              min=[cx-.5,cy-.002,rise-1],max=[cx+.5,cy+.002,rise]))
        vine.update(vineWallHeight=rise,vineExposedFaces=exposed)
    geometry = f"{model['id']}/vine/{rise:.6f}/{exposed}/{rank}/{count}/{ceiling:.3f}"
    variants[geometry] = parts
    vine.update(geometryKey=geometry,vineRank=rank,vineCount=count)


def fit_door(vine, model, door, library, variants):
    """Keep the two sides rooted while the center crosses the closed lintel."""
    angle = door["renderYaw"] - vine["renderYaw"]
    if abs(math.remainder(angle, math.pi/2)) > 1e-5 or len(model["parts"]) != 2:
        return
    axis = 0 if round(angle/(math.pi/2)) % 2 else 1
    pieces = variants.get(door.get("geometryKey"), library[door["modelId"]]["parts"])
    if len(pieces) != 8 or any(abs(vector(p["min"])[1]+.16) > .0001 or
                               abs(vector(p["max"])[1]-.16) > .0001 for p in pieces):
        return
    rise = max(vector(p["max"])[2] for p in pieces) + door.get("renderOffset", [0,0,0])[2]
    rise -= vine.get("renderOffset", [0,0,0])[2]
    if rise < 1:
        return
    parts = []
    for p in model["parts"]:
        surface = p.get("surface", "")
        layer = surface.removeprefix("CMU3DPlanetVinesSurface")
        if not layer.isdigit() or not 36681 <= int(layer) <= 36698:
            return
        first = (35523, 35226)[axis] + (int(layer)-36681)*3
        for n, (left, right) in enumerate(((-.5,-.16), (-.16,.16), (.16,.5))):
            low, high = list(vector(p["min"])), list(vector(p["max"]))
            low[axis], high[axis] = left, right
            if n == 1:
                low[2] += rise - .010
                high[2] += rise - .010
            parts.append(dict(p, label=f"{p['label']} {n}", min=low, max=high,
                              surface=f"CMU3DPlanetVineStrip{first+n}"))
    geometry = f"{model['id']}/vineDoor/{axis}/{rise:.6f}"
    variants[geometry] = parts
    vine.update(geometryKey=geometry, vineDoorHeight=rise)


def fit_ledge(vine, model, ledge, library, variants):
    if (model["id"] != "CMU3DPlanetLightVines3" or ledge.get("matchKind") != "exact" or
            abs(math.remainder(vine["renderYaw"], math.tau)) > 1e-5 or
            abs(math.remainder(ledge["renderYaw"]+math.pi/2, math.tau)) > 1e-5):
        return
    corner = ledge["modelId"].endswith("CornerSmall")
    sections = ((25,25,32,32), (0,25,25,32), (0,0,32,25)) if corner else ((0,0,7,32), (7,0,32,32))
    support = variants.get(ledge.get("geometryKey"), library[ledge["modelId"]]["parts"])
    rise = max(vector(p["max"])[2] for p in support) + ledge.get("renderOffset", [0,0,0])[2]
    rise -= vine.get("renderOffset", [0,0,0])[2]
    if rise <= 0:
        return
    parts = []
    for layer, p in enumerate(model["parts"]):
        first = 35577 + layer*5 + (0 if corner else 3)
        for n, (x0,y0,x1,y1) in enumerate(sections):
            shift = rise-.010 if n == 0 else 0
            parts.append(dict(p, label=f"{p['label']} {n}",
                              min=[x0/32-.5, y0/32-.5, vector(p["min"])[2]+shift],
                              max=[x1/32-.5, y1/32-.5, vector(p["max"])[2]+shift],
                              surface=f"CMU3DPlanetVineStrip{first+n}"))
    geometry = f"{model['id']}/vineLedge/{corner}/{rise:.6f}"
    variants[geometry] = parts
    vine.update(geometryKey=geometry)


# Original texel boundaries, measured from the upper left of the unrotated mat.
TREAD_CROPS = (
    (0,0,8,32), (8,0,16,32), (16,0,24,32), (24,0,32,32),
    (0,0,7,16), (7,0,32,14), (7,14,24,16), (24,14,32,32),
    (0,16,16,24), (0,24,8,32), (8,24,16,32), (16,16,24,32),
    (0,0,32,7), (0,7,32,32),
    (0,0,6,32), (6,0,32,32), (26,0,32,32), (0,0,26,32),
)
TREAD_SUPPORTS = {"CMU3DPlatformStrataThree", "CMU3DColonyRMCHunterStairsEast", "CMU3DColonyRMCHunterStairsCornerEast",
                  "CMU3DPlatformSandstoneWest", "CMU3DPlatformSandstoneNorth",
                  "CMU3DColonyPlatformRMCPlatformSandstoneCornerSmall"}


def tread_slot(layer, n):
    if n >= 14:
        return 29832 + 4*layer + n-14
    return (35829, 29730, 35131)[layer//4] + 14*(layer%4) + n


def fit_treads(vine, model, supports, library, variants):
    if abs(math.remainder(vine["renderYaw"], math.tau)) > 1e-5 or len(model["parts"]) != 2:
        return
    models = {s["modelId"]: round(s["renderYaw"]/(math.pi/2)) % 4 for s in supports}
    if models == {"CMU3DColonyRMCHunterStairsEast": 0, "CMU3DColonyPlatformRMCPlatformSandstoneCornerSmall": 0}:
        bands = range(4)
    elif models == {"CMU3DColonyRMCHunterStairsCornerEast": 0, "CMU3DPlatformSandstoneWest": 3}:
        bands = range(4,12)
    elif models == {"CMU3DPlatformSandstoneNorth": 2}:
        bands = range(12,14)
    elif models == {"CMU3DPlatformStrataThree": 3}:
        bands = range(14,16)
    elif models == {"CMU3DPlatformStrataThree": 1}:
        bands = range(16,18)
    else:
        return
    floor = vine.get("renderOffset", [0,0,0])[2]
    bounds = []
    for host in supports:
        yaw = host["renderYaw"]
        if abs(math.remainder(yaw, math.pi/2)) > 1e-5:
            return
        c, s = round(math.cos(yaw)), round(math.sin(yaw))
        for part in variants.get(host.get("geometryKey"), library[host["modelId"]]["parts"]):
            lo, hi = vector(part["min"]), vector(part["max"])
            bounds.append((lo, hi, c, s, hi[2]+host.get("renderOffset", [0,0,0])[2]-floor))
    result, heights = [], []
    for n in bands:
        x0,y0,x1,y1 = TREAD_CROPS[n]
        x,y = (x0+x1)/64-.5, .5-(y0+y1)/64
        z = max((top for lo,hi,c,s,top in bounds
                 if lo[0] <= c*x+s*y <= hi[0] and lo[1] <= c*y-s*x <= hi[1]), default=0)
        # A continuous edge strip clears the two slightly higher end posts.
        if n in (14,16):
            z = max(b[-1] for b in bounds)
        shift = max(0,z-.010)
        heights.append(round(shift,5))
        for p in model["parts"]:
            number = p.get("surface", "").removeprefix("CMU3DPlanetVinesSurface")
            if not number.isdigit() or not 36687 <= int(number) <= 36698:
                return
            slot = tread_slot(int(number)-36687, n)
            result.append(dict(p, label=f"{p['label']} {n}", surface=f"CMU3DPlanetVineStrip{slot}",
                               min=[x0/32-.5, .5-y1/32, vector(p["min"])[2]+shift],
                               max=[x1/32-.5, .5-y0/32, vector(p["max"])[2]+shift]))
    key = f"{model['id']}/vineStep/{bands.start}/" + "/".join(map(str, heights))
    variants[key] = result
    vine.update(geometryKey=key)


# CMU14 - fit vine surfaces to the admitted supports.
BARRICADES = {"CMU3DColonyRMCBarricadeWoodWest", "CMU3DColonyRMCBarricadeWoodEast",
              "CMU3DColonyRMCBarricadeWoodSouth", "CMU3DFieldCMBarricadeMetalNorth"}
RAILS = BARRICADES | {"CMU3DHybrisaFence", "CMU3DColonyReinforcedWindow", "CMU3DColonyReinforcedWindowFrame",
         "CMU3DDoorVariantsCMU3DSingleEngiDoor", "CMU3DMapRMCTableHunter", "CMU3DFieldRMCGrille"}


def fit_rail(vine, model, host, library, variants):
    if abs(math.remainder(vine["renderYaw"], math.tau)) > 1e-5:
        return
    kind = host["modelId"]
    yaw = host["renderYaw"]
    if abs(math.remainder(yaw, math.pi/2)) > 1e-5:
        return
    pieces = variants.get(host.get("geometryKey"), library[kind]["parts"])
    crown = max(vector(p["max"])[2] for p in pieces) + host.get("renderOffset", [0,0,0])[2]
    rise = crown - vine.get("renderOffset", [0,0,0])[2] - .010
    if rise <= 0:
        return
    width = [max(abs(vector(p[b])[i]) for p in pieces for b in ("min","max")) for i in range(2)]
    if round(yaw/(math.pi/2)) % 2:
        width.reverse()
    axis = int(width[1] < width[0])
    half = width[axis]
    table = kind == "CMU3DMapRMCTableHunter"
    # CMU14 - fit vine surfaces to the admitted supports.
    raised = 1
    if kind in BARRICADES:
        # A seven-pixel strip covers the offset rail and its narrow outside lip.
        if abs(half-.45) > .001:
            return
        side = (-math.sin(yaw), math.cos(yaw))[axis]
        if abs(side) < .999:
            return
        raised = int(side < 0)
        cut = .28125 if raised else -.28125
        bands = [(-.5,cut), (cut,.5)]
    elif table:
        bands = [(-.5,.5)]
        first = 0
    else:
        if kind == "CMU3DDoorVariantsCMU3DSingleEngiDoor":
            if host.get("doorState") != "Closed" or len(pieces) != 55 or abs(half-.193) > .001:
                return
            first = (31934,29937)[axis]
        # CMU14 - fit vine surfaces to the admitted supports.
        elif kind == "CMU3DHybrisaFence":
            if axis != 1 or abs(half-.08) > .001:
                return
            half = .09375
        elif kind == "CMU3DFieldRMCGrille":
            if axis != 1 or abs(half-.045) > .001 or vine["prototype"] != "CMVinesHeavy":
                return
            first = 29637-18
        else:
            if abs(half-.166) > .001:
                return
            first = (35523,35226)[axis]
        bands = [(-.5,-half),(-half,half),(half,.5)]
    original = vine.get("geometryKey",model["id"])
    parts = []
    for p in variants.get(original,model["parts"]):
        number = p.get("surface","").removeprefix("CMU3DPlanetVinesSurface")
        if not number.isdigit() or not 36681 <= int(number) <= 36698:
            return
        if kind in BARRICADES or kind == "CMU3DHybrisaFence":
            lo,hi = bands[raised]
            lifts = [rise if lo < ((x-15.5)/32,(15.5-y)/32)[axis] < hi else 0
                     for y in range(32) for x in range(32)]
            parts.extend(raised_runs(p["surface"],vector(p["min"])[2],vector(p["max"])[2],lifts))
            continue
        for n,(low,high) in enumerate(bands):
            a,b = list(vector(p["min"])),list(vector(p["max"]))
            a[axis],b[axis] = low,high
            # CMU14 - fit vine surfaces to the admitted supports.
            if table or n == raised:
                a[2] += rise
                b[2] += rise
            surface = p["surface"] if table else f"CMU3DPlanetVineStrip{first+len(bands)*(int(number)-36681)+n}"
            parts.append(dict(p,label=f"{p['label']} {n}",surface=surface,min=a,max=b))
    key = f"{original}/vineRail/{kind}/{axis}/{raised}/{half:.6f}/{rise:.6f}"
    variants[key] = parts
    vine.update(geometryKey=key)
# CMU14 - keep vegetation below the vine layer.


LOW_PLANTS = {
    "CMU3DFlowersbr1",
    "CMU3DFlowersbr2",
    "CMU3DFlowersbr3",
    "CMU3DFlowerspv1",
    "CMU3DFlowerspv2",
    "CMU3DFlowerspv3",
    "CMU3DFlowersy1",
    "CMU3DFlowersy4",
    "CMU3DPlanetRMCFlowersy2",
    "CMU3DRMCGrassc1",
    "CMU3DRMCGrassc4",
    "CMU3DRMCGrassd1",
    "CMU3DRMCGrassd2",
    "CMU3DRMCGrassd3",
    "CMU3DRMCGrasse1",
}


TALL_GRASS = {f"CMU3DTallJungleGrass{kind}{suffix}"
              for kind in ("Corner", "Side") for suffix in ("", "1", "2", "3")}
FULL_HEIGHT = TALL_GRASS | {"CMU3DHiveXenoTunnel"}
SHRUBS = {
    "CMU3DPlanetFernyBush01",
    "CMU3DPlanetFernyBush02",
    "CMU3DPlanetFernyBush03",
    "CMU3DPlanetRMCAlienBush1",
    "CMU3DPlanetRMCBushf1",
    "CMU3DPlanetRMCBushk2",
    "CMU3DRMCBushd3",
    "CMU3DRMCBushd4",
    "CMU3DRMCBushe1",
    "CMU3DRMCBushf2",
    "CMU3DRMCBushf3",
    "CMU3DRMCBushi1",
    "CMU3DRMCBushi2",
    "CMU3DRMCBushi4",
    "CMU3DRMCBushk3",
    "CMU3DRMCBushl2",
    "CMU3DRMCBushm4",
}
PATCH_HOSTS = SHRUBS | {"CMU3DComfyChairBlack", "CMU3DMapRMCChairComfyAlien", "CMU3DStorageRack"}
BED_SUPPORTS = LOW_PLANTS | FULL_HEIGHT


# CMU14 - fit vine surfaces to the admitted supports.
def support_top(part):
    lo, hi = vector(part["min"]), vector(part["max"])
    pitch = math.radians(part.get("pitch", 0))
    if not pitch:
        return hi[2]
    x = abs(math.sin(pitch)) * (hi[0]-lo[0])
    z = abs(math.cos(pitch)) * (hi[2]-lo[2])
    extent = math.hypot(x,z) if part.get("shape") == "Ellipsoid" else x+z
    return (lo[2]+hi[2]+extent)/2


def fit_bed(group, bed, library, variants):
    # Keep the full source footprint visible through openings in a creeping mat.
    floor = bed.get("renderOffset", [0,0,0])[2]
    if any(abs(v.get("renderOffset", [0,0,0])[2]-floor) > .001 for v in group):
        return
    # Bridge the tips of tall blades or the rim of an open tunnel. Leave
    # four thousandths of a tile for quantization and keep the support intact.
    lift = .082
    preserve = bed["modelId"] in FULL_HEIGHT
    if preserve:
        support = variants.get(bed.get("geometryKey"), library[bed["modelId"]]["parts"])
        lift = max(support_top(p) for p in support) - .008
    for entity in (group if preserve else [bed, *group]):
        model = library[entity["modelId"]]
        original = entity.get("geometryKey",model["id"])
        parts = variants.get(original,model["parts"])
        plant = entity is bed
        scale = .09/max(vector(p["max"])[2] for p in parts) if plant else 1
        key = f"{original}/vineBed"
        if preserve:
            key += f"/{lift:.6f}"
        if key not in variants:
            result = []
            for part in parts:
                a,b = list(vector(part["min"])),list(vector(part["max"]))
                if plant:
                    if b[2] > .015:
                        b[2] *= scale
                        a[2] = min(a[2]*scale,b[2]-.002)
                else:
                    # Each lifted layer has transparent borders on some sides.
                    result.extend(raised_runs(part["surface"],a[2]+lift,b[2]+lift))
                    continue
                result.append(dict(part,min=a,max=b))
            variants[key] = result
        entity.update(geometryKey=key)


# CMU14 - fit vine surfaces to the admitted supports.
def fit_patches(group, hosts, library, variants):
    # Union all coincident supports before fitting. Two chairs can share one tile.
    from build_models import part_bounds
    bounds = []
    floor = group[0].get("renderOffset", [0,0,0])[2]
    for host in hosts:
        yaw = host["renderYaw"]
        if abs(math.remainder(yaw,math.pi/2)) > 1e-5:
            return
        if abs(host.get("renderOffset",[0,0,0])[2]-floor) > .001:
            continue
        c,s = round(math.cos(yaw)),round(math.sin(yaw))
        parts = variants.get(host.get("geometryKey"),library[host["modelId"]]["parts"])
        for p in parts:
            lo,hi = part_bounds(p)
            x,y = (lo[0]+hi[0])/2,(lo[1]+hi[1])/2
            w,h = (hi[0]-lo[0])/2,(hi[1]-lo[1])/2
            bounds.append((c*x-s*y,s*x+c*y,w if c else h,h if c else w,hi[2]))
    if not bounds:
        return
    for vine in group:
        angle = vine["renderYaw"]
        if abs(math.remainder(angle,math.pi/2)) > 1e-5:
            continue
        c,s = round(math.cos(angle)),round(math.sin(angle))
        original = vine.get("geometryKey",vine["modelId"])
        source = variants.get(original,library[vine["modelId"]]["parts"])
        lifts = []
        for k in range(16):
            x,y = (k%4-1.5)/4,(1.5-k//4)/4
            u,v = c*x-s*y,s*x+c*y
            top = max((z for a,b,w,h,z in bounds if abs(a-u)<w+.126 and abs(b-v)<h+.126),default=0)
            lifts.append(max(0,top-.008))
        key = original + "/patches/" + "/".join(f"{z:.6f}" for z in lifts)
        if key not in variants:
            pixels = [lifts[(y//8)*4+x//8] for y in range(32) for x in range(32)]
            variants[key] = [run for part in source for run in raised_runs(
                part["surface"],vector(part["min"])[2],vector(part["max"])[2],pixels)]
        vine.update(geometryKey=key)


# CMU14 - non-overlapping source pixel rectangles at each support height.
# Project the original host bounds onto the vine mat, using exclusive right/bottom edges.
VINE_CROWNS = {
    "CMU3DPlanetRMCFloraTreeSnow01": (
        (11, 21, 18, 21, 0.96875),
        (21, 23, 18, 19, 0.34375),
        (21, 22, 19, 23, 0.84375),
        (22, 23, 19, 23, 0.34375),
        (11, 13, 21, 23, 0.96875),
        (13, 18, 21, 23, 1.5),
        (18, 21, 21, 23, 1.34375),
        (4, 8, 22, 23, 1.75),
        (23, 27, 22, 23, 1.6875),
        (0, 23, 23, 25, 1.84375),
        (23, 32, 23, 25, 1.78125),
    ),
    "CMU3DPlanetRMCAlienTree01": (
        (10, 27, 12, 14, 0.21875),
        (4, 18, 14, 17, 1.3125),
        (18, 27, 14, 16, 0.21875),
        (18, 28, 16, 17, 0.875),
        (4, 17, 17, 19, 1.3125),
        (17, 25, 17, 19, 1.75),
        (25, 28, 17, 20, 0.875),
        (4, 14, 19, 20, 1.3125),
        (14, 25, 19, 21, 1.75),
        (4, 6, 20, 21, 1.3125),
        (6, 10, 20, 21, 1.75),
        (10, 14, 20, 21, 1.3125),
        (25, 27, 20, 21, 0.875),
        (27, 30, 20, 21, 1.75),
        (1, 6, 21, 23, 1.3125),
        (6, 30, 21, 22, 1.75),
        (30, 31, 21, 23, 0.21875),
        (6, 29, 22, 23, 1.75),
        (29, 30, 22, 23, 1.3125),
    ),
    "CMU3DTallFloodlight": (
        (3, 7, 12, 14, 0.13),
        (7, 25, 12, 20, 2.95),
        (25, 29, 12, 14, 0.13),
        (3, 6, 14, 15, 0.13),
        (6, 7, 14, 17, 2.75),
        (25, 26, 14, 17, 2.75),
        (26, 29, 14, 15, 0.13),
        (9, 23, 20, 21, 2.75),
        (10, 15, 21, 22, 2.75),
        (15, 17, 21, 26, 0.13),
        (17, 22, 21, 22, 2.75),
        (14, 18, 26, 29, 0.13),
    ),
}


def raised_runs(surface, low, high, lifts=None):
    import surfaces
    pixels = surfaces.load_surfaces()[surface]["image"]
    assert pixels.size == (32,32)
    for y in range(32):
        x = 0
        while x < 32:
            color = pixels.getpixel((x,y))
            lift = lifts[32*y+x] if lifts is not None else 0
            start = x
            x += 1
            while x < 32 and pixels.getpixel((x,y)) == color and (
                    lifts is None or lift == lifts[32*y+x]):
                x += 1
            if color[3]:
                assert color[3] == 255
                yield dict(label=f"{surface} {start},{y}", color="#%02X%02X%02X" % color[:3],
                           min=[start/32-.5,.5-(y+1)/32,low+lift],
                           max=[x/32-.5,.5-y/32,high+lift])


def fit_crown(vine, model, host, variants):
    if any(abs(math.remainder(e["renderYaw"],math.tau)) > 1e-5 for e in (vine,host)):
        return
    if abs(vine.get("renderOffset",[0,0,0])[2]-host.get("renderOffset",[0,0,0])[2]) > .001:
        return
    original = vine.get("geometryKey", model["id"])
    source = variants.get(original,model["parts"])
    floor = vector(source[0]["min"])[2]
    key = original+"/crown/"+host["modelId"]
    if key not in variants:
        lifts = [0.] * 1024
        for left,right,top,bottom,height in VINE_CROWNS[host["modelId"]]:
            for y in range(top,bottom):
                for x in range(left,right):
                    lifts[y*32+x] = max(0,height+.004-floor)
        variants[key] = [run for part in source[:2] for run in raised_runs(
            part["surface"],vector(part["min"])[2],vector(part["max"])[2],lifts)] + source[2:]
    vine.update(geometryKey=key)
