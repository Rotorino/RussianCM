"""CMU14 Hunter Ship mop buckets in their saved positions."""
import argparse

import build_models as bm

from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from placement import vector

PROTOTYPES = bm.ROOT / "Content.CMU/Resources/Prototypes/CMU14/Maps/Ships/HunterShip/huntership_visuals.yml"
ART = "CMU14/HunterShip/obj/janitor.rsi"
PREFIX = "CMUHunterShipPlacedBucketMopbucket"
MODEL = bm.WORLD_SOURCE / "cmu_map_hunter_mop_buckets.yml"


def models():
    entries = load_yaml((bm.WORLD_SOURCE / "garrison_folded_equipment.yml").read_bytes())
    source, = (v for v in entries if v.get("id") == "CMU3DCMBucketMop")
    rows = {v["id"]: v for v in load_yaml(PROTOTYPES.read_bytes()) if v.get("type") == "entity"}
    template = component_map(rows[PREFIX + "Template"])["Sprite"]
    paint, fill = template["layers"]
    assert template["sprite"] == ART and template["noRot"] and template["enableOverrideDir"]
    assert paint["state"] == source["referenceState"] == "mopbucket"
    assert fill["visible"] is False
    tint = bytes.fromhex(paint["color"][1:])
    assert len(tint) == 3
    bottom = min(vector(p["min"])[2] for p in source["parts"])
    for owner in sorted(k for k in rows if k.startswith(PREFIX + "SouthOffset")):
        assert rows[owner]["parent"] == PREFIX + "Template"
        current = component_map(rows[owner])["Sprite"]
        assert current["overrideDir"] == "South"
        offset = vector(current["offset"])
        # Only the western pair sits on three 0.012-high floor markings.
        floor = .014 if owner.endswith(("Neg6x0", "Neg6x12")) else .002
        parts = []
        for part in source["parts"]:
            rgb = bytes.fromhex(part["color"][1:])
            assert len(rgb) == 3
            color = "#" + "".join(f"{round(c * t / 255):02X}" for c, t in zip(rgb, tint))
            shape = dict(part, color=color)
            for key in ("min", "max"):
                x, y, z = vector(part[key])
                shape[key] = (x, y, round(z - bottom + floor, 6))
            parts.append(shape)
        yield dict(type="cmu3DModel", id="CMU3DHunterMopBucket" + owner.removeprefix(PREFIX),
                   label="Hunter Ship mop bucket", status="draft", sourcePrototypes=[owner],
                   referencePrototype=owner, referenceRsi=ART, referenceState=paint["state"],
                   referenceDirection=0, sourceDirections=1, sourcePinnedFacing=True,
                   referenceTint=paint["color"], sourceSpriteOffset=current["offset"],
                   groundOffset=offset, placement="surface", parts=parts,
                   spriteStates={"mopbucket": dict(frames=[dict(parts=parts)], delays=[1])},
                   description="See SOURCES_HUNTER_MOP_BUCKETS.md.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    export_batch(MODEL, "author_hunter_mop_buckets.py", models(), parser.parse_args().check)
