"""Apply saved potted-plant displacements before the tabletop support lookup."""
import math

from placement import vector

POTS = {f"CMPottedPlant{i}": f"CMU3DPottedPlant{i}" for i in (10, 18, 21, 22, 26, 27)}
SOLIDS = {"CMWallSolaris", "CMWallSolarisReinforced", "CMWallSolarisHull",
          "CMWindowSolarisReinforced", "RMCCurtainRed"}


def _fit(value, spans):
    # Leave the central pot and stem intact where space permits. Compress
    # the part of the crown on the side that projects into the wall.
    side = 1 if value > 0 else -1
    if side not in spans:
        return value
    extent, limit = spans[side]
    inner = min(.22, .75 * limit)
    if abs(value) <= inner:
        return value
    return side * (inner + (abs(value) - inner) * (limit - inner) / (extent - inner))


def fit_pots(instances, library, records, variants):
    moved = []
    for e in instances:
        if e.get("matchKind") != "exact" or e.get("modelId") != POTS.get(e["prototype"], ""):
            continue
        sprite = records[e["id"]]["components"].get("Sprite", {})
        if "offset" not in sprite or sprite.keys() - {"type", "offset"}:
            continue
        x, y = vector(sprite["offset"])
        # The base pose already includes the prototype's 0.3-tile lift.
        if (x, y) != (0, .3):
            e["materialOffset"] = [x, y - .3]
            moved.append(e)
    if not moved:
        return

    obstacles = set()
    for e in instances:
        name = e["prototype"]
        if name not in SOLIDS and name != "RMCTelevision":
            continue
        if name == "RMCTelevision" and abs(math.sin(e["yaw"]) + 1) > .00001:
            continue
        parent = records[e["id"]]["components"]["Transform"].get("parent")
        obstacles.add((parent, *e["position"], name == "RMCTelevision"))

    for e in moved:
        if abs(e.get("renderYaw", e["yaw"])) > .00001:
            continue
        parent = records[e["id"]]["components"]["Transform"].get("parent")
        x, y, z = e["position"]
        off = e["materialOffset"]
        mid = e["modelId"]
        parts = variants.get(e.get("geometryKey"), library[mid]["parts"])
        spans = [{}, {}]
        for axis, step in enumerate(((1, 0), (0, 1))):
            for side, edge in ((-1, "min"), (1, "max")):
                cell = (parent, x + step[0]*side, y + step[1]*side, z, False)
                if cell not in obstacles:
                    continue
                extent = max(side * vector(p[edge])[axis] for p in parts)
                limit = .498 - side * off[axis]
                if 0 < limit < extent:
                    spans[axis][side] = extent, limit
        # At a shared pivot the west-facing CRT reaches -0.344. The plant
        # draws in front, with the saved root retained for identification.
        shift = 0.
        if (parent, x, y, z, True) in obstacles:
            shift = min(0., -.35 - off[1] - max(vector(p["max"])[1] for p in parts))
        if not shift and not any(spans):
            continue

        def point(value):
            a, b, h = vector(value)
            return [_fit(a, spans[0]), _fit(b, spans[1]) + shift, h]

        key = f"{mid}/saved-pot/{e['id']}"
        variants[key] = [dict(p, min=point(p["min"]), max=point(p["max"])) for p in parts]
        e["geometryKey"] = key
