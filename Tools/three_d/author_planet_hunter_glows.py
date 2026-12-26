"""Rebuild mapped Hunter Ship decorative glow layers from their fixed RSI override directions."""
import argparse
from collections import Counter
import json
import re

from PIL import Image
import yaml

import build_models as bm
import inventory
from author_planet_terrain_flora import RESOURCES, emit


PREFIX = "CMUHunterShipPlacedObjEffectHunterGlowingShape"
RSI = "CMU14/HunterShip/effects/64x96-hunter_effects.rsi"
MODELS = bm.WORLD_SOURCE / "planet_hunter_glows.yml"
ART = MODELS.with_name("planet_hunter_glows_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetHunterGlows"


def mapped_glows():
    counts = Counter()
    pattern = rb"(?ms)^- proto: (" + PREFIX.encode() + rb"\w+)\r?\n(.*?)(?=^- proto:|\Z)"
    for path in (RESOURCES / "Maps").rglob("*.yml"):
        for group in re.finditer(pattern, path.read_bytes()):
            counts[group[1].decode()] += group[2].count(b"  - uid: ")
            assert b"    - type: Sprite" not in group[2], path
    return counts


def main(check):
    counts = mapped_glows()
    kinds, _, _ = inventory.load_prototypes(bm.ROOT, include_art=False)
    resolver = inventory.Resolver(kinds["entity"])
    directory = bm.resource_file(RSI)
    meta = json.loads((directory/"meta.json").read_text(encoding="utf8"))
    states = {s["name"]:s for s in meta["states"]}
    width, height = meta["size"]["x"], meta["size"]["y"]
    occupied = {int(i) for path in bm.WORLD_SOURCE.rglob("*.yml") if path != ART
                for i in re.findall(rb"(?m)^  atlasIndex: (\d+)", path.read_bytes())}
    models, surfaces, frames = [], [], {}
    for uid in sorted(counts):
        components = inventory.component_map(resolver.resolve(uid))
        sprite, light = components["Sprite"], components["PointLight"]
        layer, = sprite["layers"]
        state = layer["state"]
        assert sprite["sprite"] == RSI and sprite["noRot"] and sprite["enableOverrideDir"]
        assert layer["shader"] == "unshaded" and sprite["drawdepth"] == "HighFloorObjects"
        assert light["color"].lower() == "#ff0000" and light["energy"] > 0
        directions = states[state].get("directions", 1)
        assert directions in (1,4) and "delays" not in states[state]
        index = ("South","North","East","West").index(sprite["overrideDir"]) if directions == 4 else 0
        key = state, index
        if key not in frames:
            slot = 33800 + len(frames)
            assert slot not in occupied and slot <= 36863
            surface = f"CMU3DPlanetHunterGlowSurface{slot}"
            sheet = Image.open(directory/(state+".png")).convert("RGBA")
            col, row = index % (sheet.width//width), index // (sheet.width//width)
            frame = sheet.crop((col*width,row*height,(col+1)*width,(row+1)*height))
            path = TEXTURES/(surface+".png")
            emit(path, bm.surfaces.png_bytes(frame), check)
            surfaces.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                                 texture="/"+path.relative_to(RESOURCES).as_posix()))
            frames[key] = surface
        ox, oy = map(float, sprite["offset"].split(","))
        # The shared deck geometry places its low floor layers up to 0.056 tiles high.
        part = dict(label="decorative glow",min=f"{ox-width/64}, {oy-height/64}, 0.059",
                    max=f"{ox+width/64}, {oy+height/64}, 0.060",color="#FFFFFF",
                    surface=frames[key],surfaceAxis="XY",unshaded=True)
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+uid,label=state.replace("_"," "),
                           status="draft",sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=RSI,
                           referenceState=state,referenceDirection=index,sourceDirections=directions,parts=[part]))
    emit(ART, yaml.safe_dump(surfaces,sort_keys=False).encode(), check)
    emit(MODELS, yaml.safe_dump(models,sort_keys=False).encode(), check)
    emit(TEXTURES/"LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(f"{sum(counts.values())} saved placements, {len(models)} exact models, {len(frames)} source frames")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
