"""CMU14 upright Hunter Ship lanterns, including their switched-on pose."""
import argparse

import build_models as bm
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from placement import vector

MODEL = bm.WORLD_SOURCE / "cmu_map_hunterlanterns.yml"
PROTOTYPES = bm.ROOT / "Content.CMU/Resources/Prototypes/CMU14/Maps/Ships/HunterShip/huntership_visuals.yml"
TEMPLATE = "CMUHunterShipPlacedRMCFlashlightLanternYautja"
SHELF = "CMU3DHunterShelfSupplyRMCFlashlightLanternYautjaSouth"
PREFIX = "CMU3DMapHunterKitLantern"
OFFSETS = ("2x14", "2x9", "3x15", "8xNeg3", "8xNeg3YoungbloodRoomOn", "Neg3xNeg2", "Neg6xNeg1")


def upright(parts, rear):
    # Rotate the textured shelf pose upright. The bottom of the RSI is at row 27.
    for p in parts:
        left, bottom, _ = vector(p["min"])
        right, top, _ = vector(p["max"])
        assert p["surfaceAxis"] == "XY"
        if bottom <= -.3125:
            depth = .118
        elif top > .25:
            depth = .101
        elif left >= -.125 and right <= .125:
            depth = .103
        else:
            depth = .114
        yield dict(p, surfaceAxis="XZ", min=(left, -depth, bottom + 11 / 32),
                   max=(right, min(depth, rear), top + 11 / 32))


def models():
    source, = (r for r in load_yaml((bm.WORLD_SOURCE / "colony_architecture_hunter_supplies.yml").read_bytes())
               if r.get("id") == SHELF)
    rows = {r["id"]: r for r in load_yaml(PROTOTYPES.read_bytes()) if r.get("type") == "entity"}
    template = rows[TEMPLATE + "Template"]
    assert "CMUStartHandheldLightOn" in component_map(rows[template["parent"]])
    sprite = component_map(template)["Sprite"]
    assert sprite["sprite"] == source["referenceRsi"] and sprite["noRot"] and sprite["enableOverrideDir"]
    assert sprite["layers"] == [dict(state="yautja"), dict(state="yautja-on", visible=False, map=["light"])]
    for name in OFFSETS:
        owner = TEMPLATE + "SouthOffset" + name
        assert rows[owner]["parent"] == template["id"]
        current = component_map(rows[owner])["Sprite"]
        assert current["overrideDir"] == "South"
        # Two high-offset lamps sit against a step or bulkhead.
        rear = {"3x15": .029, "2x14": .06}.get(name, .118)
        poses = {}
        for state in ("yautja", "yautja-on"):
            frame, = source["spriteStates"][state]["frames"]
            parts = list(upright(frame["parts"], rear))
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(source, id=PREFIX + "Offset" + name, label="Hunter Ship standing lantern",
                   sourcePrototypes=[owner], referencePrototype=owner, sourceSpriteOffset=current["offset"],
                   groundOffset=vector(current["offset"]), placement="surface",
                   parts=poses["yautja"]["frames"][0]["parts"], spriteStates=poses,
                   description="See SOURCES_MAP_HUNTERLANTERNS.md.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    export_batch(MODEL, "author_map_hunterlanterns.py", models(), parser.parse_args().check)
