"""Author the directional Strata floor overlay saved on Bosenmori grass entities."""
import argparse
import json
import re

import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

from planet_outdoor_appearance import STRATA_PAIRS, STRATA_PREFIX as MODEL_PREFIX

RSI = "CMU14/Bosenmori/Exact/30b427e768d578cdff0f.rsi"

OUTPUT = bm.WORLD_SOURCE / "planet_strata_grass.yml"
ART = OUTPUT.with_name("planet_strata_grass_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetStrataGrass"


def main(check):
    slots = {int(n) for file in bm.WORLD_SOURCE.glob("*.yml") if file != ART
             for n in re.findall(rb"(?m)^  atlasIndex: (\d+)", file.read_bytes())}
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert meta["states"] == [{"name": "source", "directions": 8}]
    with Image.open(folder / "source.png") as image:
        sheet = image.convert("RGBA")
    assert sheet.size == (256, 32)
    directions = ("South", "North", "East", "West", "SouthEast", "SouthWest", "NorthEast", "NorthWest")
    angles = (0, 180, 90, -90, 45, -45, 135, -135)
    ids = [MODEL_PREFIX + direction for direction in directions]
    models, surfaces = [], []

    frames = [sheet.crop((32*i, 0, 32*(i+1), 32)) for i in range(8)]

    def add_model(index, model_id, frame, start, directional=False):
        alpha = frame.getchannel("A")
        parts = []
        # The two masks are disjoint. A single exterior face retains the original
        # partial opacity without blending a second copy from underneath the slab.
        for layer, opacity in enumerate((255, 150, 212)):
            mask = alpha.point(lambda a: 255 if a == opacity else 0)
            if mask.getbbox() is None:
                continue
            slot = start + layer
            assert slot not in slots
            slots.add(slot)
            name = f"CMU3DPlanetStrataGrassSurface{slot}"
            paint = frame.copy()
            paint.putalpha(mask)
            file = TEXTURES / (name + ".png")
            emit(file, bm.surfaces.png_bytes(paint), check)
            surfaces.append(dict(type="cmu3DSurface", id=name, atlasIndex=slot,
                                 texture="/" + file.relative_to(RESOURCES).as_posix()))
            part = patch("Grass edge" if layer == 0 else "Translucent grass edge",
                         (-.5,-.5,.011), (.5,.5,.012), name, "XY", f"#FFFFFF{opacity:02X}")
            if layer:
                part["singleSided"] = True
            parts.append(part)
        assert set(alpha.tobytes()) <= {0, 150, 212, 255}
        models.append(dict(type="cmu3DModel", id=model_id, label="Strata grass " + directions[index],
                           status="draft", sourcePrototypes=[], referencePrototype="RMCGrassa1", referenceRsi=RSI,
                           referenceState="source", referenceDirection=index, sourceDirections=8,
                           yawOffset=-angles[index], parts=parts))
        if directional:
            models[-1]["directionalModels"] = ids

    for index, model_id in enumerate(ids):
        add_model(index, model_id, frames[index], 36700 + 2*index, directional=True)
    for number, (below, above) in enumerate(STRATA_PAIRS):
        i, j = directions.index(below), directions.index(above)
        lower, upper = frames[i], frames[j]
        # Keep the upper UID at shared texels and bake source-over exactly once.
        covered = upper.getchannel("A").point(lambda a: 255 if a else 0)
        empty = Image.new("RGBA", upper.size)
        under = Image.composite(empty, lower, covered)
        over = Image.composite(Image.alpha_composite(lower, upper), empty, covered)
        start = 36716 + 6*number
        add_model(i, ids[i] + "Under" + above, under, start)
        add_model(j, ids[j] + "Over" + below, over, start + 3)
    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)
    emit(OUTPUT, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(TEXTURES / "LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
