"""CMU14 source-tinted reinforced edge panes on Charon."""
import argparse
from copy import deepcopy

import build_models as bm
from inventory import load_yaml, component_map
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / "cmu_map_charon_panes.yml"
PROTOTYPES = bm.ROOT / "Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/CharonsCrucible/windows.yml"


def models():
    rows = {v["id"]: v for v in load_yaml(PROTOTYPES.read_bytes()) if v.get("type") == "entity"}
    source, = (item for item in load_yaml((bm.WORLD_SOURCE / "colony_architecture_edge_windows.yml").read_bytes())
               if item["id"] == "CMU3DEdgeCMWindowStrongReinforcedDirectional")
    assert source["referenceState"] == "rwindow" and source["useEntityRotation"]
    assert source["referenceRsi"] == "_RMC14/Structures/Windows/directional.rsi"
    for suffix in ("Grey", "Red"):
        name = "CMUWindowReinforcedDirectional" + suffix
        assert rows[name]["parent"] == "CMWindowReinforcedDirectional"
        sprite = component_map(rows[name])["Sprite"]
        assert set(sprite) == {"type", "color"}
        tint = sprite["color"].upper()
        assert len(tint) == 7 and tint.startswith("#")
        model = deepcopy(source)
        for part in model["parts"]:
            assert part["color"].startswith("#FFFFFF")
            part["color"] = tint + part["color"][7:]
        model.update(id="CMU3DEdge" + name, label=suffix + " reinforced edge window",
                     sourcePrototypes=[name], referencePrototype=name, referenceTint=tint,
                     bakedSpriteTint=tint, description="See SOURCES_MAP_CHARON_PANES.md.")
        yield model


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    export_batch(MODEL, "author_map_charon_panes.py", models(), parser.parse_args().check)
