"""Build the Shiva grating from the painted intervals in the original floor sprite."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODEL = "CMU3DInheritedStructureCMCatwalkShivaCloud"
SOURCE = bm.WORLD_SOURCE / "garrison_inherited_structure_cloud.yml"
ART = bm.WORLD_SOURCE / "planet_shiva_grate_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetShivaGrate"


def pieces():
    # The outside six pixels form a raised rim. The lower two-pixel bars
    # cross in one plane. Split transverse runs so no two top faces coincide.
    yield "north rim", (0, 0, 32, 6), 0, .035
    yield "south rim", (0, 26, 32, 32), 0, .035
    yield "west rim", (0, 6, 6, 26), 0, .035
    yield "east rim", (26, 6, 32, 26), 0, .035
    for x in range(7, 26, 4):
        yield f"longitudinal bar {x}", (x, 6, x+2, 26), .01, .03
    for y in range(7, 26, 4):
        for left, right in ((6, 7), (9, 11), (13, 15), (17, 19), (21, 23), (25, 26)):
            yield f"transverse bar {y} at {left}", (left, y, right, y+2), .01, .03


def main(check):
    text = SOURCE.read_text(encoding="utf-8")
    start = text.index("- type: cmu3DModel\n  id: " + MODEL + "\n")
    end = text.index("\n- type:", start)
    model, = yaml.safe_load(text[start:end])
    folder = bm.resource_file(model["referenceRsi"])
    metadata = json.loads((folder / "meta.json").read_bytes())
    image = Image.open(folder / (model["referenceState"] + ".png")).convert("RGBA")
    occupied = {int(slot) for path in bm.WORLD_SOURCE.glob("*.yml") if path != ART
                for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)", path.read_bytes())}
    covered = Image.new("RGBA", image.size)
    parts, surfaces, crops = [], [], {}
    for label, rect, low, high in pieces():
        x, y, right, bottom = rect
        crop = image.crop(rect)
        assert crop.getchannel("A").getextrema() == (255, 255) and covered.crop(rect).getbbox() is None
        covered.paste(crop, (x, y))
        key = crop.size, crop.tobytes()
        if key not in crops:
            slot = 36728 + len(crops)
            if slot in occupied:
                raise ValueError(f"Atlas slot {slot} already in use")
            name = f"CMU3DPlanetShivaGrateSurface{slot}"
            crops[key] = name
            file = FOLDER / (name + ".png")
            emit(file, bm.surfaces.png_bytes(crop), check)
            surfaces.append(dict(type="cmu3DSurface", id=name, atlasIndex=slot,
                                 texture="/" + file.relative_to(RESOURCES).as_posix()))
        parts.append(patch(label, (x/32-.5, .5-bottom/32, low), (right/32-.5, .5-y/32, high),
                           crops[key], "XY", "#FFFFFF"))
    assert covered.getchannel("A").tobytes() == image.getchannel("A").tobytes()
    model.update(parts=parts, description="Original Shiva rim and through-grating. Vertical thickness is inferred.")
    emit(SOURCE, (text[:start] + yaml.safe_dump([model], sort_keys=False).rstrip() + text[end:]).encode(), check)
    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)
    emit(FOLDER / "LICENSE.txt", f"{model['referenceRsi']} {model['referenceState']} ({metadata['license']})\n{metadata['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(bm.OUTPUT / (MODEL + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
