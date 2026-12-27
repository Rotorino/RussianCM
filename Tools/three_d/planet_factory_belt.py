"""Order overlapping Banerjee conveyor strips in the native sprite sequence."""
import math

from placement import map_allocation_order, vector

BELT = "CMU3DPlanetFactoryBelt"


def order_belts(instances, library, records, variants):
    belts = [e for e in instances if e.get("modelId") == BELT and e.get("matchKind") == "exact"]
    if len(belts) < 2:
        return
    order = map_allocation_order(records, {e["id"] for e in belts})
    ranked = []
    for e in sorted(belts, key=lambda item: (-item["position"][1], order[item["id"]])):
        x, y, z = e["position"]
        grid = records[e["id"]]["components"]["Transform"].get("parent")
        angle = e.get("renderYaw", e["yaw"])
        c, s = math.cos(angle), math.sin(angle)
        # Only rows 35 through 63 of the 64px source are painted.
        cx, cy = x + s*35/64, y - c*35/64
        dx, dy = abs(c) + abs(s)*29/64, abs(s) + abs(c)*29/64
        rank = max((n+1 for g,h,a,b,w,t,n in ranked if g == grid and h == z
                    and abs(cx-a) < dx+w-.00001 and abs(cy-b) < dy+t-.00001), default=0)
        ranked.append((grid,z,cx,cy,dx,dy,rank))
        if not rank:
            continue
        key = f"{BELT}/overlap/{rank}"
        if key not in variants:
            parts = []
            for p in library[BELT]["parts"]:
                hi = list(vector(p["max"]))
                hi[2] += rank*.00135
                parts.append(dict(p, max=hi))
            variants[key] = parts
        e["geometryKey"] = key
