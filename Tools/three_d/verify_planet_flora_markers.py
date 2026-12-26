# CMU14 - verify saved marker eligibility and preview seeded grid decals.
"""Check whether saved grass and flower markers can reach an allowed tile at map init."""
from collections import Counter
import json
import math


import build_models as bm
import inventory
from scene import WorldTransforms, decode_chunk, finite_vector, read_map


def reachable_markers(header, records, defaults, aliases, definitions):
    transforms = WorldTransforms(records, defaults)
    grids = {}
    report = {}
    for uid, record in records.items():
        prototype = record["prototype"]
        if prototype not in defaults:
            continue
        assert not record.get("postMapInit") and "RandomDecalSpawner" not in record.get("missingComponents", ())
        assert "RandomDecalSpawner" not in record["componentTypes"], (uid, "check saved spawner override")
        spec = defaults[prototype]["RandomDecalSpawner"]
        allowed = set(spec["tileWhitelist"])
        assert allowed and allowed <= definitions
        transform = transforms.local(uid)
        owner = int(transform["parent"])
        if owner not in grids:
            grid = records[owner]["components"]["MapGrid"]
            assert grid.get("tileSize", 1) == 1
            palette = {int(key): aliases.get(tile, tile) for key, tile in header["tilemap"].items()}
            grids[owner] = {(t["x"], t["y"]): palette[t["palette"]]
                            for chunk in grid["chunks"].values() for t in decode_chunk(chunk)}
        x, y = finite_vector(transform["pos"])
        # RandomDecalSpawnerSystem offsets the center by (-.5,-.5) before checking
        # the tile. The enclosing square covers every radius and angle, even at a boundary.
        radius = float(spec.get("radius", 1)) + .0001
        def span(value):
            return range(math.floor(value-.5-radius), math.floor(value-.5+radius)+1)
        cells = [grids[owner].get((a, b), "Space") for a in span(x) for b in span(y)]
        row = report.setdefault(prototype, dict(markers=0, potentiallyEligible=0, candidateTiles=Counter()))
        row["markers"] += 1
        row["candidateTiles"].update(cells)
        if allowed.intersection(cells):
            row["potentiallyEligible"] += 1
    return report


def verify(root, kinds):
    resolver = inventory.Resolver(kinds["entity"])
    defaults = {uid: inventory.component_map(resolver.resolve(uid))
                for uid in ("DecalSpawnerGrassAB", "DecalSpawnerFlowers")}
    aliases = {key: spec["target"] for key, spec in kinds.get("tileAlias", {}).items()}
    result = {}
    for path in sorted((root/"Content.CMU/Resources/Maps").rglob("*.yml")):
        raw = path.read_bytes()
        if not any(uid.encode() in raw for uid in defaults):
            continue
        header, records = read_map(path)
        result[path.relative_to(root).as_posix()] = reachable_markers(header, records, defaults, aliases, set(kinds["tile"]))
    rows = [row for markers in result.values() for row in markers.values()]
    assert rows and all(row["potentiallyEligible"] == 0 for row in rows), result
    return result


if __name__ == "__main__":
    kinds, _, _ = inventory.load_prototypes(bm.ROOT, include_art=False)
    print(json.dumps(verify(bm.ROOT, kinds), indent=2, sort_keys=True))
