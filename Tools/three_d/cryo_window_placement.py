"""Fit the inside of a directional reinforced window around a co-located cryotank."""
import math

from placement import vector


WINDOW = "CMU3DDirectionalReinforcedWindow"
URANIUM = "CMU3DEdgeUraniumReinforcedWindowDirectional"
TANKS = {"CMU3DMapRMCAlienTank" + suffix for suffix in ("", "Empty", "Broken", "Larva", "Parasite")}


def apply(instances, library, records, variants):
    def anchor(e):
        return (records[e["id"]]["components"].get("Transform", {}).get("parent"), tuple(e["position"]),
                tuple(e.get("renderOffset", (0, 0, 0))))

    tanks = {anchor(e): e for e in instances if e.get("modelId") in TANKS and e.get("matchKind") == "exact"}
    # North and south workstation housings span 28 source pixels. Preserve the outside
    # edge of a shared directional window and keep its pane centered within the sill.
    desks = {anchor(e): e for e in instances if (e.get("modelId") or "").startswith("CMU3DMapWorkstation")
             and e["modelId"].endswith(("North", "South")) and e.get("matchKind") == "exact"}
    if desks:
        for window in instances:
            if window.get("modelId") != URANIUM or window.get("matchKind") != "exact" or window.get("geometryKey"):
                continue
            desk = desks.get(anchor(window))
            if desk is None or abs(math.cos(window.get("renderYaw", window["yaw"]) -
                                            desk.get("renderYaw", desk["yaw"]))) > 1e-5:
                continue
            key = URANIUM + ":workstation"
            if key not in variants:
                parts = []
                # Scale only depth from the saved outside edge. Leave .002 tile clearance.
                ratio = (.5 - 14/32 - .002) / (7/32)
                for part in library[URANIUM]["parts"]:
                    fitted = dict(part)
                    for bound in ("min", "max"):
                        x, y, z = vector(part[bound])
                        fitted[bound] = [x, -.5 + (y+.5)*ratio, z]
                    parts.append(fitted)
                variants[key] = parts
            window["geometryKey"] = key
    if not tanks:
        return
    for window in instances:
        if window.get("modelId") != WINDOW or window.get("matchKind") != "exact" or window.get("geometryKey"):
            continue
        tank = tanks.get(anchor(window))
        if tank is None:
            continue
        angle = window.get("renderYaw", window["yaw"]) - tank.get("renderYaw", tank["yaw"])
        if abs(math.cos(angle)) > 1e-5:
            continue
        # Window -Y faces outward. The source face extends 14 pixels right and 13 left.
        pixels = 14 if math.sin(angle) > 0 else 13
        limit = -pixels / 32 - .002
        key = f"{WINDOW}:tank-clearance-{pixels}"
        if key not in variants:
            parts = []
            for part in library[WINDOW]["parts"]:
                low, high = vector(part["min"]), vector(part["max"])
                if low[1] >= limit:
                    raise ValueError(f"Tank would cross exterior face of {part['label']}")
                parts.append({**part, "max": [high[0], min(limit, high[1]), high[2]]})
            variants[key] = parts
        window["geometryKey"] = key
