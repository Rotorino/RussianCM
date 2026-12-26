"""Recessed Banerjee factory conveyors using the offset prototype's static belt."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

RSI = "_RMC14/Structures/hybrisa_misc_props/64x64.rsi"
PROTOTYPE = "RMCPropFactoryConveyerOffset"
MODELS = bm.WORLD_SOURCE / "planet_factory_belt.yml"
ART = bm.WORLD_SOURCE / "planet_factory_belt_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetFactoryBelt"


def pieces(image):
    yield "Rear stop", (0, 35, 64, 36), .0011
    for i in range(4):
        y = 36 + 6*i
        yield "Belt", (0, y, 64, y+4), .00125
        if i < 3:
            yield "Channel", (0, y+4, 64, y+6), .001
    yield "Front stop", (0, 58, 64, 59), .0011
    yield "Brass rail", (0, 59, 64, 63), .0013
    x = 0
    while x < 64:
        left = x
        while x < 64 and image.getpixel((x, 63))[3]:
            x += 1
        if left < x:
            yield "Rail foot", (left, 63, x, 64), .0011
        x += 1


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert {"name": "factory_conveyer"} in meta["states"]
    frame = Image.open(folder / "factory_conveyer.png").convert("RGBA")
    assert frame.size == (64, 64) and frame.getbbox() == (0, 35, 64, 64)
    taken = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    parts, art, lookup = [], [], {}
    rebuilt = Image.new("RGBA", frame.size)
    for label, rect, height in pieces(frame):
        crop = frame.crop(rect)
        assert crop.getchannel("A").getextrema() == (255, 255)
        rebuilt.paste(crop, rect[:2])
        key = crop.size, crop.tobytes()
        if key not in lookup:
            slot = 27483 + len(art)
            if slot in taken or slot >= 27580:
                raise ValueError(f"Unavailable belt surface {slot}")
            sid = f"CMU3DPlanetFactoryBeltArt{slot}"
            path = FOLDER / (sid + ".png")
            emit(path, bm.surfaces.png_bytes(crop), check)
            art.append(dict(type="cmu3DSurface", id=sid, atlasIndex=slot,
                            texture="/" + path.relative_to(RESOURCES).as_posix()))
            lookup[key] = sid
        l, t, r, b = rect
        parts.append(patch(label, (l/32-1, 1-b/32, 0), (r/32-1, 1-t/32, height),
                           lookup[key], "XY", "#FFFFFF"))
    assert frame.getchannel("A").tobytes() == rebuilt.getchannel("A").tobytes()
    model = dict(type="cmu3DModel", id="CMU3DPlanetFactoryBelt", label="Factory conveyor", status="draft",
                 referencePrototype=PROTOTYPE, sourcePrototypes=[PROTOTYPE], referenceRsi=RSI,
                 referenceState="factory_conveyer", sourceDirections=1, useEntityRotation=True, parts=parts,
                 description="Recessed channels, four belt strips and the original brass rail. Relief is inferred.")
    emit(MODELS, yaml.safe_dump([model], sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(FOLDER / "LICENSE.txt", f"{RSI} / factory_conveyer ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for entry in bm.load_models(MODELS):
        emit(bm.OUTPUT / (entry["id"] + ".glb"), bm.glb_bytes(entry), check)
    print(len(parts), "pieces", len(art), "surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
