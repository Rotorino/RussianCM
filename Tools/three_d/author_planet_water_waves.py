"""Refresh the four single-direction wave clips on the existing water models."""
import argparse
import json
import re
from copy import deepcopy
from textwrap import indent

import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit


MODELS = bm.WORLD_SOURCE / "garrison_water.yml"
ART = bm.WORLD_SOURCE / "planet_water_waves_art.yml"
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetWaterWaves"
# Existing deep and sea-shallow frame bindings are shared with the tinted waters.
SURFACES = {
    "RMCEntityDesertWaterShallow": (36050, 36051),
    "RMCEntityDesertWaterDeep": ("CMU3DPlanetDeepWaterFrame2", "CMU3DPlanetDeepWaterFrame3"),
    "CMFloorShallowWaterEntity": ("CMU3DPlanetRiverFrame4089", "CMU3DPlanetRiverFrame4090"),
    "CMFloorDeepWaterEntity": (36052, 36053),
}


def generate(check):
    new_slots = {slot for pair in SURFACES.values() for slot in pair if isinstance(slot, int)}
    for path in bm.WORLD_SOURCE.parent.rglob("*.yml"):
        if path != ART:
            used = set(map(int, re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", path.read_bytes())))
            if new_slots & used:
                raise ValueError(f"Water surface index collision in {path}: {new_slots & used}")

    bindings = {}
    for path in (bm.WORLD_SOURCE / "garrison_water_art.yml", bm.WORLD_SOURCE / "planet_deep_water.yml"):
        bindings.update({row["id"]: row["texture"] for row in yaml.safe_load(path.read_bytes())
                         if row["type"] == "cmu3DSurface"})
    source = MODELS.read_text(encoding="utf-8").split("- type: cmu3DModel\n")
    output = [source[0].replace("Static source-derived", "Source-derived")]
    art, credits, models = [], [], {}
    for block in source[1:]:
        model = yaml.safe_load(block)
        prototype, = model["sourcePrototypes"]
        if prototype not in SURFACES:
            output.append(block)
            continue
        folder = bm.resource_file(model["referenceRsi"])
        meta = json.loads((folder / "meta.json").read_bytes())
        state = next(st for st in meta["states"] if st["name"] == model["referenceState"])
        assert meta["size"] == {"x": 32, "y": 32} and state.get("directions", 1) == 1
        delays, = state["delays"]
        assert len(delays) == 3
        parts = model["parts"]
        with Image.open(folder / (state["name"] + ".png")) as sheet:
            frames = []
            for i, surface in enumerate((parts[0]["surface"], *SURFACES[prototype])):
                x, y = i % (sheet.width // 32) * 32, i // (sheet.width // 32) * 32
                frame = sheet.crop((x, y, x + 32, y + 32)).convert("RGBA")
                if isinstance(surface, int):
                    slot = surface
                    surface = f"CMU3DPlanetWaterWave{slot}"
                    file = TEXTURES / (surface + ".png")
                    emit(file, bm.surfaces.png_bytes(frame), check)
                    art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                                    texture="/" + file.relative_to(RESOURCES).as_posix()))
                else:
                    with Image.open(bm.resource_file(bindings[surface].removeprefix("/Textures/"))) as existing:
                        assert existing.convert("RGBA").tobytes() == frame.tobytes(), surface
                pose = deepcopy(parts)
                pose[0]["surface"] = surface
                frames.append(dict(parts=pose))
        model.update(referencePrototype=prototype, sourceSpriteOffset="0,0", sourceSpriteRotates=True,
                     useEntityRotation=True, spriteStates={state["name"]: dict(frames=frames, delays=delays)},
                     description="The original three wave frames play on the mapped water surface.")
        output.append(indent(yaml.safe_dump(model, sort_keys=False, width=110), "  ") + "\n")
        models[prototype] = dict(type="cmu3DModel", **model)
        credits.append(f"{model['referenceRsi']} / {state['name']}\n{meta['license']}\n{meta['copyright']}")
    assert models.keys() == SURFACES.keys()
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(TEXTURES / "LICENSE.txt", ("\n\n".join(credits) + "\n").encode(), check)
    emit(MODELS, ("- type: cmu3DModel\n".join(output).rstrip() + "\n").encode(), check)
    for model in models.values():
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
