# CMU14 - verify saved marker eligibility and preview seeded grid decals.
"""Exercise grid-decal seed isolation and both GLB modes for placed runtime markers."""
from collections import Counter, defaultdict
import json
import math
import struct

import build_models as bm
import inventory
from export_scene import export_region
from planet_decal_preview import MARKERS
from planet_grid_decals import source_definitions
from scene import build_scene, finite_vector, read_map


def verify(path, header, records, catalogue, defaults, seed=436):
    # Preserve the saved grid, chunks, layers and markers. Other scene models are independent.
    records = {uid: record for uid, record in records.items()
               if record["prototype"] in MARKERS or
               {"Map", "MapGrid", "DecalGrid", "DecalChunk"}.intersection(record["components"])}

    def build(value):
        preview = None if value is None else (value, path)
        result = build_scene(header, records, catalogue, [], defaults, scenery_preview=preview)
        result["map"]["path"] = path
        return result

    def generated(result):
        return [e for e in result["instances"] if "decalMarker" in e]

    saved = build(None)
    assert not generated(saved)
    result = build(seed)
    layers = generated(result)
    assert layers and layers == generated(build(seed))
    assert layers != generated(build(seed+1))
    assert saved["instances"] == [e for e in result["instances"] if "decalMarker" not in e]
    indices = [(e["decalGrid"], *e["decalIndex"]) for e in result["instances"] if "decalIndex" in e]
    assert len(indices) == len(set(indices))
    tiles = defaultdict(set)
    for e in layers:
        uid = e["decalMarkerUid"]
        marker = e["decalMarker"]
        spec = defaults[marker]["RandomDecalSpawner"]
        assert records[uid]["prototype"] == marker and e["prototype"] in spec["decals"]
        assert e["randomSpriteState"] == catalogue["decalDefinitions"][e["prototype"]]["sprite"]["state"]
        assert e["savedDecalId"] is None and e["matchKind"] == "scenery-preview"
        assert e["sceneryPreviewSeed"] == seed and e["decalZIndex"] == spec.get("zIndex", 0)
        assert e["decalTint"] == spec.get("color", "#FFFFFF")
        assert 0 <= e["decalAttempt"] < spec.get("maxDecals", 1)
        x, y = finite_vector(records[uid]["components"]["Transform"]["pos"])
        a, b = e["decalCoordinates"]
        if marker == "DecalSpawnerDirtNear":
            assert a == math.floor(a) and b == math.floor(b) and e["yaw"] == 0
            assert (a,b) not in tiles[uid]
            tiles[uid].add((a,b))
            dx = max(a-x+.5, x-.5-a-1, 0)
            dy = max(b-y+.5, y-.5-b-1, 0)
            assert math.hypot(dx,dy) <= spec["radius"]
        else:
            assert (a,b) == (x-.5,y-.5) and 0 <= e["yaw"] < math.tau
    fixture = dict(result, instances=layers, tiles=[])
    for whole in (False, True):
        blob, _ = export_region(fixture, [], [0,0,0], 2000, False, False, whole_scene=whole)
        length = struct.unpack_from("<I", blob, 12)[0]
        doc = json.loads(blob[20:20+length])
        extras = [node["extras"] for node in doc["nodes"] if "decalMarker" in node.get("extras", {})]
        assert len(extras) == len(layers)
        assert all(e["savedDecalId"] is None and e["sceneryPreviewSeed"] == seed and
                   e["savedUid"] == e["decalMarkerUid"] for e in extras)
        assert {e["sceneKey"]: e["randomSpriteState"] for e in extras} == {e["id"]: e["randomSpriteState"] for e in layers}
        assert {e["sceneKey"] for e in extras} == {e["id"] for e in layers}
        baked = {key for node in doc["nodes"] for key in node.get("extras", {}).get("decalSources", [])}
        assert baked == {e["id"] for e in layers}
    return dict(saved=len(saved["instances"]), markers=sum(e["prototype"] in MARKERS for e in records.values()),
                layers=dict(Counter(e["decalMarker"] for e in layers)))


if __name__ == "__main__":
    kinds, _, _ = inventory.load_prototypes(bm.ROOT, include_art=False)
    resolver = inventory.Resolver(kinds["entity"])
    defaults = {uid: inventory.component_map(resolver.resolve(uid)) for uid in MARKERS}
    catalogue = dict(prototypes=[], tiles=[], decalDefinitions=source_definitions(kinds),
                     mapTileMigrations={k:v["target"] for k,v in kinds.get("tileAlias", {}).items()})
    for path in sorted((bm.ROOT/"Content.CMU/Resources/Maps").rglob("*.yml")):
        data = path.read_bytes()
        if any(uid.encode() in data for uid in MARKERS):
            name = path.relative_to(bm.ROOT).as_posix()
            print(name, verify(name, *read_map(path), catalogue, defaults))
