"""Build the four saved directions of the raised Kutjevo rock edge."""
import argparse
import json
import re

import numpy as np
import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch, vec


SOURCE = bm.WORLD_SOURCE / "garrison_architecture.yml"
VARIANTS = bm.WORLD_SOURCE / "planet_kutjevo_edge.yml"
ART = bm.WORLD_SOURCE / "planet_kutjevo_edge_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetKutjevoEdge"
IDS = ["CMU3DPlatformKutjevoRock" + direction for direction in ("", "North", "East", "West")]
PROTOTYPE = "RMCPlatformKutjevoRock"
RSI = "_RMC14/Structures/platforms.rsi"
STATE = "kutjevo_rock"


def regions(heights):
    """Yield disjoint source rectangles with uniform heights in every pose."""
    grid = np.moveaxis(heights, 0, 2)
    seen = np.zeros((32, 32), dtype=bool)
    for y in range(32):
        for x in range(32):
            if seen[y, x] or not grid[y, x].any():
                continue
            valid = (grid == grid[y, x]).all(2) & ~seen
            right = x + 1
            while right < 32 and valid[y, right]:
                right += 1
            bottom = y + 1
            while bottom < 32 and valid[bottom, x:right].all():
                bottom += 1
            seen[y:bottom, x:right] = True
            yield x, y, right, bottom


def generate(check):
    text = SOURCE.read_text(encoding="utf8")
    start = text.index("- type: cmu3DModel\n  id: " + IDS[0] + "\n")
    end = text.index("\n- type:", start)
    original, = yaml.safe_load(text[start:end])
    assert original["sourcePrototypes"] == [PROTOTYPE]
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    sheet = Image.open(folder/(STATE+".png")).convert("RGBA")
    assert sheet.size == (64, 64)
    assert next(s for s in meta["states"] if s["name"] == STATE)["directions"] == 4
    occupied = {int(i) for path in bm.WORLD_SOURCE.parent.rglob("*.yml") if path != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", path.read_bytes())}
    surfaces, crops, models = [], {}, []

    def surface(image):
        key = image.size, image.tobytes()
        if key not in crops:
            slot = 36763 + len(crops)
            if slot > 36863 or slot in occupied:
                raise ValueError(f"Unavailable terrain atlas slot {slot}")
            name = f"CMU3DPlanetKutjevoEdgeSurface{slot}"
            file = FOLDER / (name + ".png")
            emit(file, bm.surfaces.png_bytes(image), check)
            crops[key] = name
            surfaces.append(dict(type="cmu3DSurface", id=name, atlasIndex=slot,
                                 texture="/" + file.relative_to(RESOURCES).as_posix()))
        return crops[key]

    # Partition at every facing's silhouette changes. Perpendicular edges
    # on a shared tile can then meet without cutting or stretching the art.
    frames = [sheet.crop((x, y, x+32, y+32)) for y in (0, 32) for x in (0, 32)]
    heights = np.where(np.stack([np.asarray(f)[:, :, 3] for f in frames]) > 0, .17, 0.)
    heights[1, 6:10, :] = np.arange(4, 0, -1)[:, None]/32
    heights[1, 10:12, :] = .013
    rectangles = list(regions(heights))
    for direction, uid in enumerate(IDS):
        frame = frames[direction]
        parts = []
        for left, top, right, bottom in rectangles:
            z = float(heights[direction, top, left])
            if not z:
                continue
            image = frame.crop((left, top, right, bottom))
            shadow = z == .013
            low = (left/32-.5, .5-bottom/32, .012 if shadow else 0)
            high = (right/32-.5, .5-top/32, z)
            label = f"rock edge {left}.{top}"
            if shadow:
                assert image.getcolors() == [(image.width*image.height, (0, 0, 0, 65))]
                parts.append(dict(label=label, min=vec(low), max=vec(high), color="#00000041", singleSided=True))
            else:
                assert image.getchannel("A").getextrema() == (255, 255)
                parts.append(patch(label, low, high, surface(image), "XY", "#FFFFFF"))
        models.append(dict(type="cmu3DModel", id=uid, label=original["label"], status="draft",
                           sourcePrototypes=[] if direction else [PROTOTYPE], referencePrototype=PROTOTYPE,
                           referenceRsi=RSI, referenceState=STATE, sourceDirections=4, referenceDirection=direction,
                           directionalModels=IDS.copy(),
                           useEntityRotation=True, yawOffset=(0, -180, -90, 90)[direction],
                           description="Directional raised rock border. The stepped profile and thickness are inferred.",
                           parts=parts))
    emit(SOURCE, (text[:start]+yaml.safe_dump(models[:1], sort_keys=False).rstrip()+text[end:]).encode(), check)
    emit(VARIANTS, yaml.safe_dump(models[1:], sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)
    emit(FOLDER/"LICENSE.txt", f"{RSI} {STATE} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
