"""Stack coincident rock borders by stock order inside their shared painted rectangles."""
from collections import defaultdict
import math

from placement import vector


def fit_edges(instances, library, records, variants):
    fit_lava_edges(instances, library, records, variants)
    groups = defaultdict(list)
    by_uid = {item["id"]: item for item in instances if item.get("prototype") == "RMCPlatformKutjevoRock"
              and item.get("matchKind") == "exact" and item.get("modelId") in library}
    if len(by_uid) < 2:
        return
    # All four poses share the original draw depth, 32px bounds and centered
    # pivot. EntityDeserializer allocates this prototype group in save order.
    for uid, record in records.items():
        item = by_uid.get(uid)
        if not item or item.get("geometryKey") or abs(math.remainder(item["renderYaw"], math.tau)) > 1e-5:
            continue
        if record["components"].get("Sprite"):
            continue
        parent = record["components"]["Transform"].get("parent")
        groups[parent, tuple(item["position"]), tuple(item.get("renderOffset", (0, 0, 0)))].append(item)
    for group in groups.values():
        if len(group) < 2:
            continue
        cells = defaultdict(list)
        for item in group:
            for index, part in enumerate(library[item["modelId"]]["parts"]):
                if part["label"].startswith("rock edge "):
                    cells[part["label"]].append((item, index, part))
        changes = defaultdict(dict)
        for stack in cells.values():
            if len(stack) < 2:
                continue
            top = max(vector(p["max"])[2] for _, _, p in stack)
            count = sum(not p.get("singleSided") for _, _, p in stack)
            if not count:
                continue
            level = 0
            for item, index, part in stack:
                low, high = vector(part["min"]), vector(part["max"])
                if part.get("singleSided"):
                    if level < count:
                        continue
                    bottom, end = top+.001, top+.002
                else:
                    bottom, end = top*level/count, top*(level+1)/count
                    level += 1
                changes[item["id"]][index] = dict(part, min=[*low[:2], bottom], max=[*high[:2], end])
        for item in group:
            updated = changes.get(item["id"])
            if not updated:
                continue
            parts = library[item["modelId"]]["parts"]
            key = item["modelId"] + "/joint/" + ",".join(
                f"{i}-{p['min'][2]:.6f}-{p['max'][2]:.6f}" for i, p in sorted(updated.items()))
            variants[key] = [updated.get(i,p) for i, p in enumerate(parts)]
            item["geometryKey"] = key


def fit_lava_edges(instances, library, records, variants):
    """Only split the height where painted panels actually meet."""
    from placement import map_allocation_order

    groups = defaultdict(list)
    for e in instances:
        if (not e["prototype"].startswith(("CMUPlatformLava","CMUPlatformCornerLava")) or
                e.get("matchKind") != "exact" or e.get("modelId") not in library or
                not e["modelId"].startswith("CMU3DPlanetPlatform") or e.get("geometryKey") or
                abs(math.remainder(e["renderYaw"],math.tau)) > 1e-5):
            continue
        parent = records[e["id"]]["components"]["Transform"].get("parent")
        groups[parent,tuple(e["position"]),tuple(e.get("renderOffset",(0,0,0)))].append(e)
    shared = {e["id"] for row in groups.values() if len(row)>1 for e in row}
    if not shared:
        return
    order = map_allocation_order(records,shared)
    for group in groups.values():
        if len(group)<2:
            continue
        cells = defaultdict(list)
        for item in sorted(group,key=lambda e:order[e["id"]]):
            for i,part in enumerate(library[item["modelId"]]["parts"]):
                if part["label"].startswith("Lava edge "):
                    cells[part["label"]].append((item,i,part))
        changes = defaultdict(dict)
        for stack in cells.values():
            if len(stack)<2:
                continue
            count = sum(not p.get("singleSided") for _,_,p in stack)
            top = max(vector(p["max"])[2] for _,_,p in stack)
            level = shadow = 0
            for item,i,p in stack:
                lo,hi = vector(p["min"]),vector(p["max"])
                if p.get("singleSided"):
                    low = (top*level/count+.001 if level else .012)+shadow*.003
                    high = low+.002
                    shadow += 1
                else:
                    low,high = top*level/count,top*(level+1)/count
                    level += 1
                    shadow = 0
                changes[item["id"]][i] = dict(p,min=[*lo[:2],low],max=[*hi[:2],high])
        for e in group:
            update = changes.get(e["id"])
            if not update:
                continue
            key = e["modelId"]+"/lava/"+",".join(
                f"{i}-{p['min'][2]:.6f}-{p['max'][2]:.6f}" for i,p in sorted(update.items()))
            variants[key] = [update.get(i,p) for i,p in enumerate(library[e["modelId"]]["parts"])]
            e["geometryKey"] = key
