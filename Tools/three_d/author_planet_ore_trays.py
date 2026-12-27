"""Pressed steel ore trays and the four loaded poses mapped on Charon."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

SOURCE = bm.WORLD_SOURCE / "planet_ore_trays.yml"
ART = SOURCE.with_name("planet_ore_trays_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetOreTrays"

# Painted spires, expressed as source x, y and inferred height in pixels.
PEAKS = {
    "Empty": (),
    "4": ((25, 5, 12), (19, 11, 7), (6, 8, 8)),
    "5": ((6, 10, 7), (26, 6, 10), (22, 12, 7)),
    "6": ((7, 10, 7), (25, 10, 7)),
    "7": (),
}


def facets(image, empty, peaks):
    y, x = np.indices((32, 32))
    # Recessed grate and back lip, folded front flange and two raised side rails.
    steel = np.select([y == 22, y == 20, y >= 19, x < 2, x >= 30, y < 13, y == 18],
                      [2, 5, 4, 4, 4, 4, 3], default=1)
    ore = np.full((32, 32), 4)
    for u, v, height in peaks:
        distance = np.maximum(abs(x-u), abs(y-v)) + np.minimum(abs(x-u), abs(y-v)) // 2
        ore = np.maximum(ore, 2 * ((height - distance + 1) // 2))
    levels = np.where(np.any(image != empty, axis=2), ore, steel)
    levels[image[:, :, 3] == 0] = 0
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
    models, art, credits, known = [], [], [], {}
    prefix = "CMU14/Objects/CharonsCrucible/"
    empty = np.asarray(Image.open(bm.resource_file(prefix+"CMUPyrotriniumTrayEmpty.rsi")/"icon.png").convert("RGBA"))
    for suffix, peaks in PEAKS.items():
        proto = "CMUPyrotriniumTray" + suffix
        rsi = prefix + proto + ".rsi"
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/"meta.json").read_bytes())
        assert meta["states"] == [{"name": "icon"}]
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
        image = np.asarray(Image.open(folder/"icon.png").convert("RGBA"))
        assert image.shape == (32, 32, 4) and set(np.unique(image[:, :, 3])) == {0, 255}
        parts = []
        for i, (l,t,r,b,height) in enumerate(facets(image, empty, peaks)):
            crop = image[t:b, l:r]
            key = crop.shape, crop.tobytes()
            if key not in known:
                slot = 30300 + len(art)
                assert slot < 30500 and slot not in used, slot
                surface = f"CMU3DOreTrayFace{slot}"
                path = DIR / (surface+".png")
                emit(path, bm.surfaces.png_bytes(Image.fromarray(crop)), check)
                art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                                texture="/" + path.relative_to(RESOURCES).as_posix()))
                known[key] = surface
            # The pressed pan sits above the rails. Leave clearance for the
            # table rivets beneath the center while the outside lips bear weight.
            bottom = 1/128 if t < 18 and b > 13 and l < 30 and r > 2 else 0
            parts.append(patch(f"Tray section {i}", (l/32-.5,.5-b/32,bottom), (r/32-.5,.5-t/32,height/32),
                               known[key], "XY", "#FFFFFF"))
        models.append(dict(type="cmu3DModel", id="CMU3DPlanet"+proto[3:], label="Pyrotrinium tray "+suffix,
                           status="draft", sourcePrototypes=[proto], referencePrototype=proto,
                           referenceRsi=rsi, referenceState="icon", sourceDirections=1, placement="surface",
                           useEntityRotation=True, parts=parts))
    # This tinted long rack supplies the two stacks in the ore room.
    rsi = "CMU14/Structures/CM13/tables.rsi"
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/"meta.json").read_bytes())
    credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
    rack = np.array(Image.open(folder/"longrack.png").convert("RGBA"))
    rack[:, :, :3] = np.rint(rack[:, :, :3] * np.array([129,135,147]) / 255)
    rack[rack[:, :, 3] == 0] = 0
    slot = 30500
    assert slot not in used
    surface = "CMU3DPlanetCharonLongRackFace"
    path = DIR / (surface+".png")
    emit(path, bm.surfaces.png_bytes(Image.fromarray(rack[2:30])), check)
    art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                    texture="/" + path.relative_to(RESOURCES).as_posix()))
    # Include one transparent border pixel at both ends of the contact footprint.
    # The north toolbox overhangs by a pixel while its base rests on the shelf.
    parts = [patch("Long rack deck", (-.5,-14/32,.898), (.5,14/32,.948), surface, "XY", "#FFFFFF")]
    for x in (-14,14):
        for y in (-10,10):
            parts.append(dict(label=f"Post {x} {y}", min=f"{(x-1)/32},{(y-1)/32},0",
                              max=f"{(x+1)/32},{(y+1)/32},0.898", color="#313338"))
    for z in (.11,.49):
        for i in (5,13,21):
            parts.append(dict(label=f"Cross shelf {i} at {z}", min=f"-0.49,{(9-i)/32},{z}",
                              max=f"0.49,{(16-i)/32},{z+.045}", color="#42454B"))
    proto = "CMURackLongColor818793"
    models.append(dict(type="cmu3DModel", id="CMU3DPlanetCharonLongRack", label="Charon tinted long rack",
                       status="draft", sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=rsi,
                       referenceState="longrack", sourceDirections=1, supportSurface="Long rack deck",
                       bakedSpriteTint="#818793", referenceTint="#818793",
                       useEntityRotation=True, parts=parts))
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
