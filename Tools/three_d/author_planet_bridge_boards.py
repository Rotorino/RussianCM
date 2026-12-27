"""Tyrargo plank piles on the Charon lava bridge, in all four RSI directions."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_canal_grates import strips
from author_planet_terrain_flora import RESOURCES, emit, patch

RSI = "CMU14/Structures/Tyrargo/tyrargo_props.rsi"
PROTOTYPE = "CMUTyrargoPropTyrargoBoards1"
MODELS = bm.WORLD_SOURCE / "planet_bridge_boards.yml"
ART = bm.WORLD_SOURCE / "planet_bridge_boards_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetBridgeBoards"


def upper(direction, x, y):
    # The overlying plank ends at the dark seam in each independently drawn pose.
    if direction == 0:
        return y <= 23 - x // 4 and x <= 17 + y // 4
    if direction == 1:
        return x >= 10 and y <= 20
    if direction == 2:
        return x >= 9 + y // 6 and y >= 12 - x // 7
    return x >= 12 - y // 5 and y <= 12 + x // 3


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert {"name": "boards_2", "directions": 4} in meta["states"]
    sheet = Image.open(folder / "boards_2.png").convert("RGBA")
    assert sheet.size == (64, 64)
    taken = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    art, models, lookup = [], [], {}
    names = ["CMU3DPlanetBridgeBoards" + side for side in ("South", "North", "East", "West")]
    for i, name in enumerate(names):
        left, top = 32 * (i % 2), 32 * (i // 2)
        frame = sheet.crop((left, top, left + 32, top + 32))
        mask = Image.new("RGBA", frame.size)
        for y in range(32):
            for x in range(32):
                mask.putpixel((x, y), (255 if upper(i, x, y) else 0, 0, 0, frame.getpixel((x, y))[3]))
        # Undo the cardinal world yaw here to match Sprite.noRot at placement.
        angle = (0, 180, -90, 90)[i]
        frame = frame.rotate(angle)
        parts = []
        for rect, tier in strips(mask.rotate(angle)):
            crop = frame.crop(rect)
            key = crop.size, crop.tobytes()
            if key not in lookup:
                slot = 27406 + len(art)
                if slot in taken or slot >= 27580:
                    raise ValueError(f"Unavailable bridge surface {slot}")
                sid = f"CMU3DPlanetBridgeBoardsArt{slot}"
                path = FOLDER / (sid + ".png")
                emit(path, bm.surfaces.png_bytes(crop), check)
                art.append(dict(type="cmu3DSurface", id=sid, atlasIndex=slot,
                                texture="/" + path.relative_to(RESOURCES).as_posix()))
                lookup[key] = sid
            l, t, r, b = rect
            parts.append(patch("Upper plank" if tier == 2 else "Lower plank",
                               (l/32-.5, .5-b/32, .010), (r/32-.5, .5-t/32, .010 + tier*.045),
                               lookup[key], "XY", "#FFFFFF"))
        models.append(dict(type="cmu3DModel", id=name, label="Tyrargo board pile", status="draft",
                           referencePrototype=PROTOTYPE, sourcePrototypes=[PROTOTYPE] if i == 0 else [],
                           referenceRsi=RSI, referenceState="boards_2", sourceDirections=4,
                           referenceDirection=i, directionalModels=names, useEntityRotation=True, parts=parts,
                           description="Original plank outlines and grain. Board thickness and overlap relief are inferred."))
    emit(MODELS, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(FOLDER / "LICENSE.txt", f"{RSI} / boards_2 ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(model), check)
    print(len(models), "models", len(art), "surfaces", [len(m["parts"]) for m in models])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
