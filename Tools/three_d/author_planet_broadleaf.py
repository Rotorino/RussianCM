"""Bind each CMU broadleaf body choice to its source-matched broadleaf geometry."""
import argparse
import json

import yaml

import build_models as bm
import inventory
from scene import random_sprite_index, resolve_random_sprite
from author_planet_terrain_flora import RESOURCES, emit

OUTPUT = bm.WORLD_SOURCE / "planet_broadleaf_variants.yml"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    trees = {}
    for file in ("garrison_environment.yml", "garrison_outdoors.yml"):
        for row in inventory.load_yaml((bm.WORLD_SOURCE / file).read_text(encoding="utf8")):
            if row["id"].startswith("CMU3DBroadleafTree"):
                trees[row["referenceState"]] = row
    source = RESOURCES / "Prototypes/CMU14/Entities/Structures/Flora/Trees/trees.yml"
    families = inventory.load_yaml(source.read_text())
    basefile = bm.ROOT / "Resources/Prototypes/_RMC14/Entities/Structures/Flora/Trees/trees.yml"
    resolver = inventory.Resolver({r["id"]:r for r in [*inventory.load_yaml(basefile.read_text()), *families]})
    models, credits = [], []
    for uid in ("CMUFloraTree", "CMUFloraTreeLarge"):
        c = inventory.component_map(resolver.resolve(uid))
        sprite = c["Sprite"]
        assert sprite["noRot"] and sprite["layers"][0]["map"] == ["body"]
        choices, = c["RandomSprite"]["available"]
        assert len(choices["body"]) == 6 and set(choices["body"].values()) == {""}
        rsi = sprite["sprite"]
        meta = json.loads((bm.ROOT / "Resources/Textures" / rsi / "meta.json").read_text())
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}")
        for state in choices["body"]:
            original = trees[state]
            assert original["referenceRsi"].removeprefix("/Textures/") == rsi
            assert any(r["name"] == state for r in meta["states"])
            # Preserve the editable geometry used by the matching RMC tree; the catalog's
            # single layer key differs between the stock 'random' layer and CMU's 'body'.
            model = dict(original, id="CMU3DPlanet" + state.capitalize(), label=f"CMU broadleaf {state}",
                         sourcePrototypes=[], referencePrototype=uid, randomSpritePrototypes=[uid],
                         randomSpriteLayer="body", description=f"Uses the {original['id']} geometry for {uid}'s "
                         f"selected body state {state}. The source sprite controls variant selection.")
            models.append(model)
    index = random_sprite_index(models)
    for model in models:
        uid = model["referencePrototype"]
        assert resolve_random_sprite({"prototype":uid}, {"body":[model["referenceState"],None]}, index[uid])
        assert not resolve_random_sprite({"prototype":uid}, None, index[uid])
        assert not resolve_random_sprite({"prototype":uid}, {"body":["unknown",None]}, index[uid])
    emit(OUTPUT, yaml.safe_dump(models, sort_keys=False, width=110).encode(), args.check)
    for model in models:
        checked = bm.validate_model(model)
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(checked), args.check)
    note = ("# Planetary broadleaf trees\n\nCMU normal and large broadleaf trees choose one of six body states "
            "at runtime. Each state uses the corresponding geometry from garrison_environment.yml or "
            "garrison_outdoors.yml, including that assembly's inferred depth and branch construction. "
            "The two source RSI credits follow.\n\n" + "\n\n".join(credits) + "\n")
    emit(bm.OUTPUT / "SOURCES_PLANET_BROADLEAF.md", note.encode(), args.check)
    print("Verified twelve body selections across two randomized tree prototypes.")


if __name__ == "__main__":
    main()
