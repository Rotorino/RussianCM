"""Preserve floor-object sprite order where Charon grass, fungi and plated planters intersect."""
from collections import defaultdict
from math import floor
from placement import vector, map_allocation_order


def fit_grass(instances, library, records, variants):
    groups = defaultdict(list)
    for e in instances:
        if ((e.get("modelId") in ("CMU3DPlanetPlanterBoxPlatedDark", "CMU3DPlanetPlanterBoxPlatedDarkEmpty") or
                (e.get("modelId") and e["modelId"].startswith("CMU3DPlanetCharon") and
                e["prototype"].startswith("CMUCharonsCrucibleFloraAlien") and ("grass" in e["prototype"] or "Mushroom" in e["prototype"] or
                e["prototype"].startswith(("CMUCharonsCrucibleFloraAlienCupPlant",
                                           "CMUCharonsCrucibleFloraAlienChilliBush", "CMUCharonsCrucibleFloraAlienRedBulb",
                                           "CMUCharonsCrucibleFloraAlienLeafyBush"))))) and
                not e.get("geometryKey") and not e.get("renderYaw")):
            parent = records[e["id"]]["components"]["Transform"].get("parent")
            groups[parent,e["position"][2],e.get("elevation",0)].append(e)
    if not groups:
        return
    order = map_allocation_order(records,{e["id"] for row in groups.values() for e in row})
    for row in groups.values():
        row.sort(key=lambda e:(-e["position"][1],order[e["id"]]))
        cells = defaultdict(list)
        ranks, after = [], [0]*len(row)
        edges = []
        planter = [e["modelId"].startswith("CMU3DPlanetPlanterBoxPlated") for e in row]
        # Use the same height range throughout a connected cluster of overlapping sprites.
        roots = list(range(len(row)))
        def root(i):
            while roots[i] != i:
                roots[i] = roots[roots[i]]
                i = roots[i]
            return i
        for i,e in enumerate(row):
            x,y,_ = e["position"]
            cx,cy = floor(x),floor(y)
            rank = 0
            for a in range(cx-1,cx+2):
                for b in range(cy-1,cy+2):
                    for j in cells.get((a,b),()):
                        px,py,_ = row[j]["position"]
                        if max(abs(x-px),abs(y-py)) < .99999:
                            rank = max(rank,ranks[j]+1)
                            edges.append((j,i))
                            roots[root(i)] = root(j)
            ranks.append(rank)
            cells[cx,cy].append(i)
        beds = {root(i) for i,is_bed in enumerate(planter) if is_bed}
        for j,i in reversed(edges):
            after[j] = max(after[j],after[i]+1)
        for i,e in enumerate(row):
            count = ranks[i]+after[i]+1
            if count == 1:
                continue
            bed = root(i) in beds
            group = "bed" if bed else "grass"
            key = f"{e['modelId']}/{group}/{ranks[i]}/{count}"
            if key not in variants:
                parts = []
                for p in library[e["modelId"]]["parts"]:
                    lo,hi = list(vector(p["min"])),list(vector(p["max"]))
                    # Keep the planter panels grounded and its drainage well below the lip.
                    base,span,scale = (.135,.16,.5) if bed else (.014,.26,.9)
                    # Preserve rooted blades. Put each shadow just ahead of the prior crown.
                    if p["label"] in ("Ground shadow", "Contact shadow"):
                        hi[2] = base + span*ranks[i]/count
                        lo[2] = hi[2]-.002
                    else:
                        hi[2] = base + (span*ranks[i] + hi[2]*scale)/count
                        lo[2] = 0 if planter[i] else .01
                    parts.append(dict(p,min=lo,max=hi))
                variants[key] = parts
            e.update(geometryKey=key,grassOrder=ranks[i],grassSpan=count)

    _clear_lava_panels(instances, library, records, variants, groups)


def _clear_lava_panels(instances, library, records, variants, groups):
    """Keep default-depth lava borders above FloorObjects even at off-grid offsets."""
    edges = [e for e in instances if e.get("modelId") in library and
             e["modelId"].startswith("CMU3DPlanetPlatform") and
             e["prototype"].startswith(("CMUPlatformLava","CMUPlatformCornerLava")) and
             e.get("matchKind") == "exact" and abs(e.get("renderYaw",0)) < 1e-5]
    if not edges:
        return
    cells = defaultdict(list)
    for level, row in groups.items():
        for plant in row:
            if plant["modelId"].startswith("CMU3DPlanetPlanterBox"):
                continue
            parts = variants.get(plant.get("geometryKey"),library[plant["modelId"]]["parts"])
            top = max(vector(p["max"])[2] for p in parts)
            x,y,_ = plant["position"]
            cells[level,floor(x),floor(y)].append((x,y,top))
    for e in edges:
        x,y,z = e["position"]
        level = records[e["id"]]["components"]["Transform"].get("parent"),z,e.get("elevation",0)
        plants = [(px-x,py-y,h) for i in range(floor(x)-1,floor(x)+2)
                  for j in range(floor(y)-1,floor(y)+2)
                  for px,py,h in cells.get((level,i,j),())
                  if abs(px-x)<.99999 and abs(py-y)<.99999]
        if not plants:
            continue
        original = e.get("geometryKey",e["modelId"])
        parts = variants.get(original,library[e["modelId"]]["parts"])
        changes = {}
        for i,p in enumerate(parts):
            lo,hi = list(vector(p["min"])),list(vector(p["max"]))
            tip = max((h for px,py,h in plants if lo[0]-.49999<px<hi[0]+.49999 and
                       lo[1]-.49999<py<hi[1]+.49999),default=0)
            if not tip:
                continue
            # A shared monotone transform keeps the joints in order. Anchor solid feet.
            def raised(z):
                return max(z,tip+.006+.5*(z-.014))
            high = raised(hi[2])
            low = raised(lo[2]) if lo[2] else 0
            if abs(high-hi[2])+abs(low-lo[2])>1e-7:
                lo[2],hi[2] = low,high
                changes[i] = dict(p,min=lo,max=hi)
        if changes:
            key = original+"/plants/"+",".join(
                f"{i}-{p['min'][2]:.6f}-{p['max'][2]:.6f}" for i,p in changes.items())
            variants[key] = [changes.get(i) or dict(p,min=vector(p["min"]),max=vector(p["max"]))
                             for i,p in enumerate(parts)]
            e["geometryKey"] = key
