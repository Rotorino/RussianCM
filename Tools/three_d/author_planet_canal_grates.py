"""Author the coagulation tank walkways over Banerjee's animated shallow water."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

RSI = "_RMC14/Structures/Filtration/32x32.rsi"
WORLD = bm.WORLD_SOURCE
MODELS = WORLD / "planet_canal_grates.yml"
ART = WORLD / "planet_canal_grates_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCanalGrates"


def strips(image):
    # Split the shadowed underframe from the walking surface. Merge identical
    # horizontal spans vertically without filling gaps between the metal bars.
    spans = {}
    for y in range(33):
        row = []
        if y < 32:
            for x in range(32):
                red, _, _, alpha = image.getpixel((x, y))
                assert alpha in (0, 255)
                row.append((1 if red < 55 else 2) if alpha else 0)
        active = {}
        x = 0
        while x < len(row):
            left, level = x, row[x]
            while x < len(row) and row[x] == level:
                x += 1
            if level:
                key = left, x, level
                active[key] = spans.pop(key, y)
        for (left, right, level), top in spans.items():
            yield (left, top, right, y), level
        spans = active


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert meta["size"] == {"x": 32, "y": 32}
    taken = {int(n) for path in WORLD.parent.rglob("*.yml") if path != ART
             for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", path.read_bytes())}
    surfaces, models, lookup = [], [], {}
    for suffix in ("NE1", "NE2", "NE3", "NE4", "NE5", "NMid", "NW1", "NW2", "NW3",
                   "SE1", "SE2", "SW1", "SW2"):
        prototype = "RMCCoagulationCatwalk" + suffix
        state = "northmid" if suffix == "NMid" else suffix.lower()
        assert {"name": state} in meta["states"]
        image = Image.open(folder / (state + ".png")).convert("RGBA")
        assert image.size == (32, 32)
        parts = []
        for rect, tier in strips(image):
            crop = image.crop(rect)
            key = crop.size, crop.tobytes()
            if key not in lookup:
                slot = 26840 + len(surfaces)
                if slot in taken or slot >= 27500:
                    raise ValueError(f"Unavailable canal surface {slot}")
                sid = f"CMU3DPlanetCanalGrateArt{slot}"
                path = FOLDER / (sid + ".png")
                emit(path, bm.surfaces.png_bytes(crop), check)
                surfaces.append(dict(type="cmu3DSurface", id=sid, atlasIndex=slot,
                                     texture="/" + path.relative_to(RESOURCES).as_posix()))
                lookup[key] = sid
            l, t, r, b = rect
            label = "Underframe" if tier == 1 else "Deck"
            parts.append(patch(f"{label} {len(parts)+1}",
                               (l/32-.5, .5-b/32, .014),
                               (r/32-.5, .5-t/32, .032 if tier == 1 else .052),
                               lookup[key], "XY", "#FFFFFF"))
        models.append(dict(type="cmu3DModel", id="CMU3DPlanetCanalGrate"+suffix,
                           label="Coagulation catwalk "+suffix, status="draft",
                           sourcePrototypes=[prototype], referencePrototype=prototype,
                           referenceRsi=RSI, referenceState=state, sourceDirections=1,
                           useEntityRotation=True,
                           parts=parts))
    emit(MODELS, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)
    emit(FOLDER / "LICENSE.txt",
         f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT / (model["id"]+".glb"), bm.glb_bytes(model), check)
    print(len(models), "models", len(surfaces), "surfaces", [len(m["parts"]) for m in models])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
