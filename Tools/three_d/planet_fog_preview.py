# CMU14 - saved and timed fog preview support.
"""Round-start preview for anchored timed fog. Runtime deletion stays server-owned."""
from math import floor, isfinite

MARKER = "RMCFogSpawner15"
CHILD = "RMCFogWall15"


def preview_fog(records, defaults, prototypes, finite_vector, header, decode_chunk):
    marker = defaults.get(MARKER, {})
    fog = defaults.get(CHILD, {})
    if ("Marker" not in marker or "EntityTableSpawner" in marker or
            marker.get("RandomSpawner") != {"type": "RandomSpawner", "prototypes": [CHILD], "chance": 1} or
            not fog.get("Transform", {}).get("anchored") or "Fog" not in fog or
            fog.get("TimedDespawn", {}).get("lifetime") != 900):
        return records

    result = records
    for uid, row in records.items():
        if (row["prototype"] != MARKER or row.get("postMapInit") or row.get("missingComponents") or
                set(row.get("componentTypes", ())) != {"Transform"}):
            continue
        transform = row["components"]["Transform"]
        parent = records.get(transform.get("parent"), {}).get("components", {})
        if ("MapGrid" not in parent or parent.get("Transform", {}).get("rot", 0) or
                transform.get("rot", 0) or parent.get("MapGrid", {}).get("tileSize", 1) != 1):
            continue
        position = finite_vector(transform.get("pos", "0,0"))
        # The spawner scatters by at most 0.2 on each axis. Only a centered
        # marker on a unit grid is certain to snap back to this exact center.
        if any(not isfinite(x) or x - floor(x) != .5 for x in position):
            continue
        x, y = map(floor, position)
        grid = parent["MapGrid"]
        size = int(grid.get("chunkSize", 16))
        chunk = next((c for c in grid["chunks"].values()
                      if finite_vector(c["ind"]) == (x // size, y // size)), None)
        tile = next((t for t in decode_chunk(chunk) if t["x"] == x and t["y"] == y), None) if chunk else None
        if not tile or header["tilemap"].get(int(tile["palette"])) in (None, "Space"):
            continue
        if result is records:
            result = records.copy()
        result[uid] = dict(row, prototype=CHILD, fogMarker=MARKER)
        prototypes.setdefault(CHILD, {"id": CHILD, "classification": "visual"})
    return result


def matches(entity, model):
    return (entity.get("fogMarker") == MARKER and entity["prototype"] == CHILD and
            entity.get("fogLifetimeSeconds") == 900 and entity.get("spriteState") == "smoke" and
            entity.get("outdoorPresentation") == "source atmosphere" and
            model["id"] == "CMU3DPlanetSmokeSouth" and model.get("referenceRsi") == "_RMC14/Effects/fog.rsi")
