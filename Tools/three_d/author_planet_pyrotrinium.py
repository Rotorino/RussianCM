"""Extrude the seven mapped Charon pyrotrinium clusters along their painted ridges."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

SOURCE = bm.WORLD_SOURCE / "planet_pyrotrinium.yml"
ART = SOURCE.with_name("planet_pyrotrinium_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetPyrotrinium"

# Pixel centers, facet slopes and inferred peak heights in source pixels.
# Separate lobes retain the low saddle between adjacent points.
PEAKS = {
    "": [(7, 5, 1, 1, 12), (12, 11, 1, 1, 8), (19, 8, 1, 1, 10), (11, 18, 1, 1, 6), (21, 16, 1, 1, 7)],
    "2": [(12, 14, 1, 1, 7), (17, 13, 1, 1, 8), (20, 19, 1, 1, 5)],
    "3": [(21, 8, 1, 1, 12), (16, 13, 1, 1, 8), (11, 17, 1, 1, 8), (19, 20, 1, 1, 6)],
    "4": [(18, 5, 2, 1, 13), (22, 12, 1, 1, 8), (15, 14, 1, 1, 6)],
    "5": [(13, 9, 1, 1, 8), (17, 13, 1, 1, 6), (20, 15, 1, 1, 5)],
    "6": [(15, 10, 1, 1, 8), (19, 11, 1, 1, 7), (11, 15, 1, 1, 6)],
    "7": [(15, 13, 1, 1, 9), (12, 19, 1, 1, 5), (18, 19, 1, 1, 7)],
}


def blocks(image, peaks):
    y, x = np.indices(image.shape[:2])
    h = np.maximum.reduce([z - np.maximum(dx * abs(x - u), dy * abs(y - v)) - np.minimum(abs(x - u), abs(y - v)) // 2 for u, v, dx, dy, z in peaks])
    # Merge adjacent cells of the same height into closed solid prisms.
    levels = np.where(image[:, :, 3], np.maximum(2, 3 * ((h + 1) // 3)), 0)
    for row, col in zip(*np.nonzero(levels)):
        t, l = int(row), int(col)
        height = int(levels[t, l])
        if not height:
            continue
        r, b = l + 1, t + 1
        while r < 32 and levels[t, r] == height:
            r += 1
        while b < 32 and np.all(levels[b, l:r] == height):
            b += 1
        levels[t:b, l:r] = 0
        yield l, t, r, b, height


def generate(check):
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    art, models, credits = [], [], []
    for suffix, peaks in PEAKS.items():
        proto = "CMUPyrotriniumCrystal" + suffix
        rsi = f"CMU14/Objects/CharonsCrucible/{proto}.rsi"
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / "meta.json").read_bytes())
        assert meta["states"] == [{"name": "icon"}]
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
        image = np.asarray(Image.open(folder / "icon.png").convert("RGBA"))
        assert image.shape == (32, 32, 4) and set(np.unique(image[:, :, 3])) == {0, 255}
        parts = []
        for i, (l, t, r, b, height) in enumerate(blocks(image, peaks)):
            crop = image[t:b, l:r]
            low, high = (l/32-.5, .5-b/32, 0), (r/32-.5, .5-t/32, height/32)
            label = f"Crystal facet {i}"
            if np.all(crop == crop[0, 0]):
                color = "#" + bytes(crop[0, 0, :3]).hex().upper()
                part = patch(label, low, high, None, "XY", color)
                del part["surface"], part["surfaceAxis"]
            else:
                slot = 29200 + 100 * int(suffix or 0) + i
                assert i < 100 and slot not in used, slot
                used.add(slot)
                surface = f"CMU3DPyrotriniumFacet{slot}"
                path = DIR / (surface + ".png")
                emit(path, bm.surfaces.png_bytes(Image.fromarray(crop)), check)
                art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                                texture="/" + path.relative_to(RESOURCES).as_posix()))
                part = patch(label, low, high, surface, "XY", "#FFFFFF")
            parts.append(part)
        model = dict(type="cmu3DModel", id="CMU3DPlanet" + proto[3:], label="Pyrotrinium cluster " + (suffix or "base"),
                     status="draft", sourcePrototypes=[proto], referencePrototype=proto,
                     referenceRsi=rsi, referenceState="icon", sourceDirections=1, placement="surface",
                     useEntityRotation=True, parts=parts)
        if suffix == "4":
            # The saved pivot sits in a tabletop seam. Probe a solid point on the tall northern spire.
            tip = next(p for p in parts if "surface" not in p and bm.vector(p["min"])[1] > .12)
            model.update(supportProbePart=tip["label"], sourceSpriteRotates=True, sourceSpriteOffset="0,0",
                         spriteStates={"icon": dict(frames=[dict(parts=deepcopy(parts))], delays=[1.])})
        models.append(model)
    emit(SOURCE, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(DIR/"LICENSE.txt", "\n".join(credits).encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(SOURCE):
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(model), check)
    print(len(art), "surfaces", [len(m["parts"]) for m in models])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
