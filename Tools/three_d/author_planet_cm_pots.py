"""Regenerate CM furniture plants while retaining their Garrison bindings."""
import argparse
from itertools import groupby
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, vec

RSI = "_RMC14/Structures/Furniture/potted_plants.rsi"
WORLD = bm.WORLD_SOURCE / "garrison_plants.yml"
ART = WORLD.with_name("planet_cm_pots_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetCMPots"
FOOT = {21: 32, 22: 31, 29: 32, 2: 31, 17: 31, 20: 31, 26: 31, 27: 31, 28: 31}


SECOND = WORLD.with_name("garrison_remaining_plants.yml")
ART2 = WORLD.with_name("planet_cm_pots_extra_art.yml")
EXTRA = {1: 31, 10: 31, 18: 31, 30: 32, 14: 31, 24: 31}


THIRD = WORLD.with_name("garrison_models.yml")
SMALL = dict.fromkeys((0, 4, 5, 7, 8, 9, 11, 13, 16), 31)
TOPIARY = {6: 31}
ART3 = WORLD.with_name("planet_cm_pots_small_art.yml")
ART4 = WORLD.with_name("planet_cm_pots_topiary_art.yml")


BLENDED = {19: 31, 23: 31}
ART5 = WORLD.with_name("planet_cm_pots_blended_art.yml")


def state_name(n):
    return "applebush" if n == 0 else f"pottedplant_{n}"


def section(n, x, y):
    # Fore/aft centre and half-depth in source pixels. Keep branch volumes
    # staggered in depth while the flared lips overhang their tapered bases.
    if n == 19:
        if y >= 19:
            return "dark square planter", 0, (6 if y < 25 else 4.5)
        if y >= 14 and 13 <= x <= 16:
            return "olive trunk", 0, 2.5
        radius = 3 if y < 4 else 5 if y < 10 else 6
        return "olive branches", (-1.25 if x < 14 else 1.25), max(1.5, radius - (2.5 if abs(x-14) >= 6 else 0))
    if n == 23:
        if y >= 23:
            return "silver rim" if y < 27 else "round foot", 0, (4 if y < 27 else 3)
        return "narrow lime foliage", 0, (1.5 if y < 10 or abs(x-15.5) > 2.5 else 3.5)
    if n in (0, 9, 13, 16):
        if y >= (22 if n == 0 else 20 if n == 9 else 23):
            return "square container", 0, (6 if y < 26 else 5)
        if n == 9:
            return "forked shoots", (-1 if x < 16 else 1), (1.25 if y < 16 else 1)
        if n == 13:
            return "low fronds", (-1.25 if x < 14 else 1 if x > 18 else 0), (2 if y < 17 else 3)
        if n == 16:
            if x < 11:
                return "left trumpet", -1.5, (2 if y < 13 else 1.25)
            if x > 20:
                return "right trumpet", 1.5, (2.5 if y < 12 else 1.5)
            return "central bloom", 0, (3.75 if y < 11 else 2.75)
        return "shrub", (1 if x < 16 else -1), (3 if y < 10 or abs(x-15.5) >= 7 else 5.5)
    if n in (5, 6, 7, 8, 11):
        if y >= (22 if n in (6, 7) else 20):
            radius = 4 if n == 7 else 6
            radius -= 1 if y >= 26 else 0
            return "rounded rim" if y < 26 else "foot", 0, radius - (1.5 if abs(x-15.5) >= radius-2 else 0)
        if n == 7:
            if 15 <= x < 17 and y >= 7:
                return "burgundy stem", 0, 1.25
            return "pearl flower", (-.75 if x < 15 else .75), (2 if y < 7 else 1.25)
        if n == 11:
            return "thorny cactus", 0, (2.75 if 13 <= x < 19 else 1)
        if n == 5:
            return "olive spray", (-1.5 if x < 14 else 1.5 if x >= 18 else 0), (1.25 if y < 5 or y > 17 else 3.25)
        radius = 4 if n == 6 else 6
        if y < 4 or y > 15:
            radius -= 2
        return "topiary", 0, max(1.25, radius - (2 if abs(x-15) >= radius-1 else 0))
    if n == 10:
        if y >= 22:
            return "square planter", 0, (4.75 if y < 25 else 4)
        if y >= 16 or (y >= 13 and 13 <= x < 19):
            return "forked trunk", 0, (2 if y < 18 else 1.5)
        # The canopy breaks into three independently rounded lobes.
        centre, shift = (8, -1.5) if x < 12 else (23, 1.5) if x >= 20 else (16, 0)
        return "olive crown", shift, (2.25 if y < 3 else 3.25 if abs(x-centre) >= 3 or y >= 13 else 5)
    if n == 18:
        if y >= 21:
            return "orchid bowl", 0, (4 if abs(x - 15.5) >= 4.5 else 6)
        if y >= 17:
            return "basal rosette", 0, (3 if y < 20 else 4)
        if x >= 16:
            return "violet blossom", (-1 if y < 7 else 1), (1.25 if x >= 21 else 2)
        return "orchid stalk", 0, 1
    if n == 30:
        if y >= 19:
            return "ceramic planter", 0, (4 if x < 11 or x >= 20 else 6)
        return "clustered canes", (1 if x < 15 else -1), (2 if y < 3 or x <= 11 or x >= 19 else 3.25)
    if n == 14:
        if y >= 25:
            return "low square planter", 0, (5 if y < 29 else 4)
        return "rosette", (1.5 if x < 14 else -1 if x >= 18 else 0), (2 if y < 19 else 3.5)
    if n == 24:
        if y >= 26:
            return "narrow pot", 0, (3 if abs(x-15.5) >= 3 else 4.25)
        if y < 7:
            return "upper bud", 0, (1.25 if y < 2 else 2.25)
        if 14 <= x <= 16:
            return "central stem", 0, (1.25 if y < 18 else 3)
        if y < 16:
            return "upper leaf", (-1 if x < 14 else 1), 3
        return "draped leaf", (2 if x < 14 else -2), (2 if y >= 23 else 3.25)
    if n == 17:
        if y >= 23:
            radius = 4.25 if y < 26 else 3.5
            return "silver pot", 0, radius - (1.25 if abs(x - 15) >= 3 else 0)
        if 14 <= x <= 16 and y >= 12:
            return "sapling stem", 0, 1
        left = x <= 15
        return "sapling leaves", (-1 if left else 1), (2 if y < 14 else 1.5)
    if n in (1, 2, 26):
        if y >= 21:
            if n != 2 and (x < 8 or x >= 24):
                return "frond tip", (-2 if x < 8 else 2), 1.25
            depth = 6 if y < 26 else 5
            return "square rim" if y < 26 else "base", 0, depth
        if n == 2:
            if 14 <= x <= 16 and y >= 10:
                return "palm cane", 0, 1.75
            if x < 14:
                return "lower leaf" if y >= 15 else "upper leaf", (-2 if y >= 15 else 2), 2.75
            return "crown" if y < 11 else "side leaf", (-1 if y < 11 else 1), (4 if y < 11 else 3)
        if x <= 11:
            return "outer west frond", -2, 2.25
        if x >= 21:
            return "outer east frond", 2, 2.25
        if y >= 14:
            return "inner stems", 0, 1.5
        return "drooping crown", (1 if x < 16 else -1), 3.25
    if n == 20:
        if y >= 21:
            return "dark planter", 0, (5 if y < 26 else 4.5)
        if x <= 11 and 7 <= y < 15:
            return "left pitcher", -1.5, 2
        if 17 <= x <= 19 and 10 <= y < 16:
            return "right pitcher", 1.5, 2
        return "curved stems", (0 if x < 20 else 1), 1.25
    if n in (27, 28):
        distance = abs(x - 15.5)
        if y >= 17:
            radius = 7 if y < 23 else 6 if y < 28 else 5
            return "terracotta lip" if y < 23 else "clay foot", 0, radius - (2 if distance >= radius - 2 else 0)
        if n == 27:
            if y < 5:
                return "blossom", 0, (1.75 if y < 3 else 1.25)
            radius = 4 if y < 8 else 6
            return "ribbed barrel", 0, max(1.5, radius - (4 if distance >= 6 else 2 if distance >= 4 else 0))
        if x < 12:
            return "west arm", -1.5, 1.75
        if x >= 17:
            return "east arm", 1.5, 2
        return "upright cactus", 0, 2.5
    if n == 21:
        if y >= 20:
            radius = 8 if y < 23 else 7 if y < 27 else 6
            return "ceramic", 0, radius - (2 if abs(x - 16) >= radius - 2 else 0)
        if y >= 14 and 13 <= x <= 20:
            return "fork", 0, 2.5
        left = x < 17
        distance = abs(x - (10 if left else 23))
        radius = 3 if y < 4 or y >= 14 else 6
        return ("left crown" if left else "right crown"), (-2 if left else 2), max(1, radius - (2 if distance >= 5 else 0))
    if n in (4, 22):
        if y >= 23:
            return "foot", 0, (6 if y < 25 else 5 if y < 28 else 4) - (2 if abs(x - 16) >= 4 else 0)
        radius = min(6, 1 + (y - 4) // 3)
        return "conifer", 0, max(1, radius - (2 if abs(x - 16) >= radius - 1 else 0))
    if y >= 15:
        return "timber planter", 0, (6.25 if y < 18 or y >= 29 else 5.5)
    if x < 12:
        return "left spray", -2, 2
    if x >= 19:
        return "right spray", 2, 2
    return "canes", 0, 3 if y >= 6 else 2


def blocks(image, n, feet):
    active = {}
    for y in range(feet[n] + 1):
        row = {}
        for key, pixels in groupby(range(32), lambda x: section(n, x, y)
                                   if y < feet[n] and image.getpixel((x, y))[3] else None):
            if key is None:
                continue
            run = list(pixels)
            k = (run[0], run[-1] + 1, key)
            row[k] = active.pop(k, y)
        for (x0, x1, profile), top in active.items():
            yield (x0, top, x1, y), profile
        active = row


def regenerate(check, world, art_path, feet, first, last, existing):
    art = {}
    models = []
    chunks = re.split(r"(?m)(?=^- type: cmu3DModel$)", world.read_text(encoding="utf-8"))
    # Use a stable authoring order so later additions never renumber earlier surfaces.
    for n in feet:
        i, = (idx for idx, part in enumerate(chunks)
              if re.search(rf"(?m)^  id: CMU3DPottedPlant{n}$", part))
        chunk = chunks[i]
        model, = yaml.safe_load(chunk)
        state = state_name(n)
        assert model["sourcePrototypes"] == [f"CMPottedPlant{n}"]
        model.update(referencePrototype=f"CMPottedPlant{n}", referenceRsi=RSI, referenceState=state,
                     description=f"Fixed {state} silhouette and original paint. Fore/aft contours inferred. Keeps surface support.",
                     parts=[])
        image = Image.open(bm.resource_file(RSI) / (state + ".png")).convert("RGBA")
        assert image.size == (32, 32) and image.getbbox()[3] == feet[n]
        partial = any(image.getchannel("A").histogram()[1:255])
        assert partial == (n in BLENDED)
        for box, (label, centre, depth) in blocks(image, n, feet):
            x0, y0, x1, y1 = box
            part = dict(label=label, min=vec(((x0-16)/32, (centre-depth)/32, (feet[n]-y1)/32)),
                        max=vec(((x1-16)/32, (centre+depth)/32, (feet[n]-y0)/32)), color="#FFFFFF")
            crop = image.crop(box)
            if crop.getcolors(1) and crop.getpixel((0, 0))[3] == 255:
                part["color"] = "#%02X%02X%02X" % crop.getpixel((0, 0))[:3]
            else:
                data = bm.surfaces.png_bytes(crop)
                if data not in existing and data not in art:
                    index = first + len(art)
                    assert index <= last
                    # The shared planter material draws only the exterior of a closed blended box.
                    blended = any(crop.getchannel("A").histogram()[1:255])
                    prefix = "CMU3DPlanetPlantersSurface" if blended else "CMU3DPlanetCMPotSurface"
                    uid = f"{prefix}{index}"
                    file = TEXTURES / (uid + ".png")
                    emit(file, data, check)
                    # Keep names and artwork stable where Charon temple stairs took the pending slots.
                    slot = index
                    if 32734 <= index <= 32843:
                        slot += 225 if index <= 32824 else 248
                    art[data] = dict(type="cmu3DSurface", id=uid, atlasIndex=slot,
                                     texture="/" + file.relative_to(RESOURCES).as_posix())
                part.update(surface=(existing.get(data) or art[data])["id"], surfaceAxis="XZ")
            model["parts"].append(part)
        chunks[i] = yaml.safe_dump([model], sort_keys=False, width=110)
        models.append(model)
    assert len(models) == len(feet)
    emit(art_path, yaml.safe_dump(list(art.values()), sort_keys=False).encode(), check)
    emit(world, "".join(chunks).encode(), check)
    existing.update(art)
    print(len(art), "surfaces")
    return models


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    existing = {}
    models = regenerate(check, WORLD, ART, FOOT, 28505, 28762, existing)
    models += regenerate(check, SECOND, ART2, EXTRA, 28763, 28999, existing)
    models += regenerate(check, SECOND, ART3, SMALL, 32734, 33049, existing)
    models += regenerate(check, THIRD, ART4, TOPIARY, 33050, 33099, existing)
    models += regenerate(check, SECOND, ART5, BLENDED, 28887, 28999, existing)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        print(model["id"], len(model["parts"]))
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)
