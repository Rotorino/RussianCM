"""Bind the original directional shore frames to the existing desert and beach water models."""
import argparse
from copy import deepcopy
import json
import re
from textwrap import indent

import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit
from author_planet_water_waves import MODELS


VARIANTS = bm.WORLD_SOURCE / "planet_shore_waves.yml"
ART = bm.WORLD_SOURCE / "planet_shore_waves_art.yml"
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetShoreWaves"
FAMILIES = {
    "RMCEntityDesertWaterShallowEdge": (36500, 3),
    "RMCEntityDesertWaterShallowCorner": (36512, 3),
    "RMCEntityDesertWaterShallowCornerEdge": (36524, 3),
    "AUEntityShepBeachEdge": (36536, 9),
    "AUEntityShepBeachCorner": (36572, 9),
    "AUEntityShepBeachCornerEdge": (36608, 9),
}


def generate(check):
    slots = {slot for first, count in FAMILIES.values() for slot in range(first + 1, first + 4 * count)}
    for path in bm.WORLD_SOURCE.parent.rglob("*.yml"):
        if path != ART:
            used = set(map(int, re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", path.read_bytes())))
            if slots & used:
                raise ValueError(f"Shore surface index collision in {path}: {slots & used}")
    old_surfaces = {row["id"]: row["texture"] for row in yaml.safe_load(
        (bm.WORLD_SOURCE / "garrison_water_art.yml").read_bytes())}
    source = MODELS.read_text(encoding="utf-8").split("- type: cmu3DModel\n")
    output = [source[0]]
    surfaces, variants, models, credits = [], [], [], []
    for block in source[1:]:
        base = yaml.safe_load(block)
        prototype, = base["sourcePrototypes"]
        if prototype not in FAMILIES:
            output.append(block)
            continue
        start, count = FAMILIES[prototype]
        folder = bm.resource_file(base["referenceRsi"])
        meta = json.loads((folder / "meta.json").read_bytes())
        state = next(s for s in meta["states"] if s["name"] == base["referenceState"])
        assert state["directions"] == 4 and all(len(row) == count for row in state["delays"])
        assert meta["size"] == {"x": 32, "y": 32} and len(base["parts"]) == 1
        ids = [base["id"] + suffix for suffix in ("", "North", "East", "West")]
        with Image.open(folder / (state["name"] + ".png")) as sheet:
            for direction, uid in enumerate(ids):
                frames = []
                for frame in range(count):
                    index = direction * count + frame
                    x, y = index % (sheet.width // 32) * 32, index // (sheet.width // 32) * 32
                    image = sheet.crop((x, y, x + 32, y + 32)).convert("RGBA")
                    parts = deepcopy(base["parts"])
                    if index == 0:
                        old = bm.resource_file(old_surfaces[parts[0]["surface"]].removeprefix("/Textures/"))
                        with Image.open(old) as first:
                            assert first.convert("RGBA").tobytes() == image.tobytes(), old
                    else:
                        slot = start + index
                        surface = f"CMU3DPlanetShoreWave{slot}"
                        file = TEXTURES / (surface + ".png")
                        emit(file, bm.surfaces.png_bytes(image), check)
                        surfaces.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                                             texture="/" + file.relative_to(RESOURCES).as_posix()))
                        parts[0]["surface"] = surface
                    frames.append(dict(parts=parts))
                model = dict(base, id=uid, referencePrototype=prototype, referenceDirection=direction,
                             directionalModels=ids.copy(), sourcePrototypes=[prototype] if direction == 0 else [],
                             sourceSpriteOffset="0,0", sourceSpriteRotates=True, useEntityRotation=True,
                             yawOffset=(0, -180, -90, 90)[direction], parts=deepcopy(frames[0]["parts"]),
                             spriteStates={state["name"]: dict(frames=frames, delays=state["delays"][direction])},
                             description="The mapped shore follows the original directional wave frames.")
                record = dict(type="cmu3DModel", **model)
                models.append(record)
                if direction == 0:
                    output.append(indent(yaml.safe_dump(model, sort_keys=False, width=110), "  ") + "\n")
                else:
                    variants.append(record)
        credits.append(f"{base['referenceRsi']} / {state['name']}\n{meta['license']}\n{meta['copyright']}")
    assert len(models) == len(FAMILIES) * 4 and len(surfaces) == len(slots)
    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)
    emit(VARIANTS, yaml.safe_dump(variants, sort_keys=False, width=110).encode(), check)
    emit(MODELS, ("- type: cmu3DModel\n".join(output).rstrip() + "\n").encode(), check)
    emit(TEXTURES / "LICENSE.txt", ("\n\n".join(credits) + "\n").encode(), check)
    for model in models:
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
