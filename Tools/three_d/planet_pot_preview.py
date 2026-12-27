"""CMU14 - seeded previews for both potted plant spawner components."""
import hashlib
import json
from collections import defaultdict
import math
from random import Random



CM = "CMPottedPlantRandom"
BASE = "PottedPlantRandom"
CM_POOL = tuple(f"CMPottedPlant{i}" for i in range(31))
BASE_POOL = tuple(f"PottedPlant{i}" for i in range(27) if i not in (9, 25))
BLOOM = "PottedPlant26"


def pools(marker, components):
    # Both component handlers run at MapInit before the marker is queued for deletion.
    spec = components.get("EntityTableSpawner", {})
    table = spec.get("table")
    if (marker not in (CM, BASE) or spec.get("offset") != 0 or
            table != {"__type_tag__": "GroupSelector", "children": [{"id": k} for k in BASE_POOL]}):
        return ()
    random = components.get("RandomSpawner")
    if marker == BASE:
        return (BASE_POOL,) if random is None else ()
    if random != {"type": "RandomSpawner", "offset": 0, "prototypes": list(CM_POOL), "chance": 1}:
        return ()
    return CM_POOL, BASE_POOL


def preview_stacks(records, defaults, seed, path):
    """Keep both parent UIDs at coincident marker sites. These are preview choices only."""
    if seed is None:
        return {}
    sites = defaultdict(list)
    for uid, record in records.items():
        marker = record["prototype"]
        if (marker not in (BASE, CM) or record.get("postMapInit") or record.get("missingComponents")
                or set(record.get("componentTypes", ())) != {"Transform"}):
            continue
        tr = record["components"]["Transform"]
        grid = tr.get("parent")
        if "MapGrid" not in records.get(grid, {}).get("components", {}) or tr.get("rot"):
            continue
        origin = (grid, *map(float, tr["pos"].split(",")))
        for index, pool in enumerate(pools(marker, defaults.get(marker, {}))):
            key = json.dumps([seed, path, uid, marker, index]).encode()
            child = Random(hashlib.sha256(key).digest()).choice(pool)
            sites[origin].append((uid, marker, index, child))
    return dict(sites)


def expand(records, defaults, preview, prototypes):
    stacks = preview_stacks(records, defaults, *preview)
    if not stacks:
        return records
    result = records.copy()
    next_id = max(records) + 1
    for rows in stacks.values():
        for order, (uid, marker, index, child) in enumerate(rows):
            child_id = uid if index == 0 else next_id
            next_id += int(index != 0)
            result[child_id] = dict(records[uid], prototype=child, potMarker=marker, potMarkerUid=uid,
                                    potSpawner=index, potOrder=order, potCount=len(rows))
            prototypes.setdefault(child, {"id": child, "classification": "visual"})
    return result


FIELDS = ("potMarker", "potMarkerUid", "potSpawner", "potOrder", "potCount")


def matches(entity, model):
    marker = entity["potMarker"]
    index = entity.get("potSpawner")
    if (marker not in (CM, BASE) or index not in ((0, 1) if marker == CM else (0,)) or
            not isinstance(entity.get("potMarkerUid"), int)):
        return False
    size, order = entity.get("potCount"), entity.get("potOrder")
    pool = CM_POOL if marker == CM and not index else BASE_POOL
    return (isinstance(order, int) and size in (1, 2, 4) and 0 <= order < size and
            (size == 1 if marker == BASE else size > 1 and order % 2 == index) and
            entity["prototype"] in pool and entity["prototype"] in model["sourcePrototypes"] and
            entity.get("randomSpriteState") == model["referenceState"])


# Bottom-exclusive row 32 in the source RSI. Other pool members end at 31.
LAST_ROW = {"CMPottedPlant21", "CMPottedPlant29", "CMPottedPlant30", "CMPottedPlant3",
            "PottedPlant21", "PottedPlant14", "PottedPlant3", "PottedPlant6"}


def fit(instances, library, records):
    from placement import vector
    sites = defaultdict(list)
    for item in instances:
        if "potMarker" not in item:
            continue
        grid = records[item["id"]]["components"]["Transform"]["parent"]
        sites[grid, tuple(item["position"])].append(item)
    for items in sites.values():
        count = items[0]["potCount"]
        if count == 1 or len(items) != count:
            continue
        # Divide the original footprint into disjoint depth intervals. Later client
        # sprites face south in front of earlier ones. Preserve every X/Z texel.
        bounds = []
        for item in items:
            parts = library[item["modelId"]]["parts"]
            bounds.append((min(vector(p["min"])[1] for p in parts), max(vector(p["max"])[1] for p in parts)))
        floor = max(e.get("renderOffset", [0, 0, 0])[2] for e in items)
        # All source frames have the same offset. Some paint the very last row.
        foot = any(e["prototype"] in LAST_ROW for e in items)
        for item, (lo, hi) in zip(items, bounds):
            scale = (.44 / count - .002) / (hi - lo)
            center = .22 - (item["potOrder"] + .5) * .44 / count
            shift = center - scale * (lo + hi) / 2
            yaw = item.get("renderYaw", item["yaw"])
            dx, dy, _ = item.get("renderOffset", [0, 0, 0])
            item["potDepthScale"] = scale
            item["renderOffset"] = [dx - math.sin(yaw)*shift, dy + math.cos(yaw)*shift,
                                    floor + int(foot and item["prototype"] not in LAST_ROW) / 32]
