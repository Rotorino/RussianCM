"""Fit the two sides of the planted bench assemblies, preserving the saved XY anchors."""
import math
from placement import vector

PLANTER = "CMU3DConcretePlanter"
BENCH = ("CMU3DTanBenchLeft", "CMU3DTanBenchRight")
RAIL = "CMU3DStrataHandrail"

# Horizontal painted runs in the stock planter RSI, including the open feet.
RUNS = (
    (5,6,((3,8),(23,28))), (6,7,((2,9),(22,29))), (7,8,((1,10),(21,30))),
    (8,25,((1,30),)), (25,26,((2,29),)), (26,27,((3,28),)), (27,30,((4,27),)),
    (30,32,((4,28),)), (32,42,((4,27),)), (42,43,((3,28),)), (43,44,((2,29),)),
    (44,61,((1,30),)), (61,62,((1,9),(22,30))), (62,63,((2,8),(23,29))),
    (63,64,((3,7),(24,28))),
)


def split(x0, y0, x1, y1):
    """Return disjoint runs, joining adjacent equal edges before emitting geometry."""
    pieces = []
    last = {}
    for top, bottom, ranges in ((-9999,5,()), *RUNS, (64,9999,())):
        low, high = max(y0,(48-bottom)/32), min(y1,(48-top)/32)
        if high-low < .00001:
            continue
        spans = []
        start = x0
        for l,r in ranges:
            left, right = max(x0,(l-16)/32), min(x1,(r-16)/32)
            if right <= left:
                continue
            if left > start:
                spans.append((start,left,False))
            spans.append((left,right,True))
            start = right
        if x1 > start:
            spans.append((start,x1,False))
        active = {}
        for span in spans:
            if span[1]-span[0] < .00001:
                continue
            if span in last:
                item = last[span]
                item[1] = low
            else:
                item = [span[0],low,span[1],high,span[2]]
                pieces.append(item)
            active[span] = item
        last = active
    return pieces


def fit_parts(parts, dx, dy, sign, foreground):
    # For a seat in front, mount the lower frame on the recessed trough.
    # Behind the planter only the uncovered sections of the plain metal boxes are visible.
    def mount(z):
        return z if z >= .368 else .305+z*(.368-.305)/.368
    result = []
    for p in parts:
        a,b,c = vector(p["min"])
        d,e,f = vector(p["max"])
        if foreground and c >= .368:
            result.append(p)
            continue
        x0,x1 = sorted((dx-sign*b,dx-sign*e))
        y0,y1 = sorted((dy+sign*a,dy+sign*d))
        for l,t,r,u,inside in split(x0,y0,x1,y1):
            if inside and not foreground:
                continue
            left,right = sorted((sign*(t-dy),sign*(u-dy)))
            lower,upper = sorted((sign*(dx-l),sign*(dx-r)))
            result.append(dict(p,min=[left,lower,mount(c) if inside else c],
                               max=[right,upper,mount(f) if inside else f]))
    return result


# CMU14 - seated yellow flowers preserve the source ordering on planted lattice tiles.
_YELLOW_BEDS = {"CMU3DFlowersy1": 54401, "CMU3DPlanetRMCFlowersy2": 54403}
_LATTICE = "CMU3DPlanetRMCPlanterBox"


def fit_bed_flowers(instances, library, records, variants):
    """Fit only intact co-located plants, after grid elevation has been applied."""
    pots = {}
    flowers = []
    for obj in instances:
        model = obj.get("modelId")
        if model != _LATTICE and model not in _YELLOW_BEDS:
            continue
        if obj.get("matchKind") != "exact" or obj.get("geometryKey") or model not in library:
            continue
        if abs(obj.get("renderYaw", 0)) > 1e-5:
            continue
        parent = records.get(obj["id"], {}).get("components", {}).get("Transform", {}).get("parent")
        if parent is None:
            continue
        offset = obj.get("renderOffset", (0, 0, 0))
        key = (parent, *obj["position"], *offset, obj.get("elevation", 0))
        if model == _LATTICE:
            pots[key] = obj["id"] if key not in pots else None
        else:
            flowers.append((key, obj))
    if not pots or not flowers:
        return
    lattice = library[_LATTICE]["parts"]
    if len(lattice) != 64 or {round(vector(p["max"])[2], 4) for p in lattice} != {.05, .13}:
        return
    for key, flower in flowers:
        if pots.get(key) is None:
            continue
        model = flower["modelId"]
        slot = _YELLOW_BEDS[model]
        variant = model + "/planted"
        if variant not in variants:
            parts = library[model]["parts"]
            fitted = []
            for part in parts:
                a, b = vector(part["min"]), vector(part["max"])
                if part.get("surface") == "CMU3DPlanetGroundcoverSurface" + str(33611 if slot == 54401 else 33614):
                    layers = [(.05, slot), (.13, slot + 1)]
                else:
                    rim = max(abs(a[0] + b[0]), abs(a[1] + b[1])) >= .75
                    layers = [(.13 if rim else .05, None)]
                for rise, texture in layers:
                    placed = dict(part, min=[a[0], a[1], a[2]+rise], max=[b[0], b[1], b[2]+rise])
                    if texture is not None:
                        placed["surface"] = "CMU3DPlanetGroundcoverSurface" + str(texture)
                    fitted.append(placed)
            if len(fitted) != len(parts) + 1:
                continue
            variants[variant] = fitted
        flower["geometryKey"] = variant
        flower["flowerBed"] = pots[key]


def fit_planters(instances, library, records, variants):
    fit_bed_flowers(instances, library, records, variants)
    pots = [i for i in instances if i.get("modelId")==PLANTER and i.get("matchKind")=="exact"
            and not i.get("geometryKey") and abs(i.get("renderYaw",0))<1e-5]
    if not pots or library[PLANTER].get("referenceState") != "planter":
        return
    def parent(i):
        return records[i["id"]]["components"]["Transform"].get("parent")
    for peer in instances:
        model = peer.get("modelId")
        if model not in (*BENCH,RAIL) or peer.get("geometryKey") or peer.get("matchKind") != "exact":
            continue
        parts = library[model]["parts"]
        if any(p.get("surface") or p.get("shape","Box")!="Box" or p.get("yaw") or p.get("pitch") for p in parts):
            continue
        yaw = peer["renderYaw"]
        if abs(math.cos(yaw)) > 1e-5:
            continue
        sign = 1 if math.sin(yaw)>0 else -1
        for pot in pots:
            dx,dy = (peer["position"][j]-pot["position"][j] for j in (0,1))
            if abs(dx)>.5 or min(abs(dy),abs(dy-1))>.09 or parent(peer)!=parent(pot):
                continue
            if abs(peer.get("elevation",0)-pot.get("elevation",0))>.001:
                continue
            if model==RAIL and (abs(dx)>.001 or sign!=1):
                continue
            # Both benches and planters use Objects. The offset-adjusted bounds have
            # the same bottom at equal Y. The handrail sorts behind the planter.
            foreground = model in BENCH and dy < 0
            fitted = fit_parts(parts, dx,dy,sign,foreground)
            if not fitted:
                continue
            key = f"{model}/planter/{dx:.8f}/{dy:.8f}/{sign}"
            variants[key] = fitted
            peer["geometryKey"] = key
            if foreground:
                key = PLANTER+"/recess"
                def lower(v):
                    x,y,z = vector(v)
                    return [x,y,z*.4]
                variants[key] = [dict(p,min=lower(p["min"]),max=lower(p["max"])) for p in library[PLANTER]["parts"]]
                pot["geometryKey"] = key
            break
