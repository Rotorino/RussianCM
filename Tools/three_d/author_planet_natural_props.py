"""Source-matched stones, forked shrub and snow stump for the existing natural prop bindings."""
import argparse
from itertools import groupby
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import ART, RESOURCES, emit, patch

WORLD = ART.with_name("garrison_natural_final_cloud.yml")
OUT = ART.with_name("planet_natural_props_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetNaturalProps"
STATES = {"RMCRock06": "rock06", "RMCBushg3": "bushg3", "RMCStump1": "treestump"}


def stone(x, y):
    # Preserve the original six chip and shard heights. Each fracture rises
    # from a solid foot and falls away toward the perimeter of its own stone.
    if y < 7 and x < 18:
        return (.073, 5, 5) if x < 10 else (.065, 14, 5)
    if y < 11 and x < 12:
        return .052, 7, 9
    if y < 15 and x > 16:
        return .186, 21, 11
    return (.32, 10, 20) if x < 18 else (.137, 25, 22)


def geometry(frame, state, register):
    size = frame.width
    half = size/64
    offset = .7 if state == "treestump" else 0
    shadow = frame.copy()
    shadow.putalpha(frame.getchannel("A").point(lambda a: a if a < 255 else 0))
    parts = [patch("Ground shadow", (-half, -half+offset, .007), (half, half+offset, .010),
                   register(shadow), "XY", "#FFFFFF")]
    bottom = frame.getchannel("A").point(lambda a: 255 if a == 255 else 0).getbbox()[3]

    def surface(label, low, high, axis, tile):
        if tile.getcolors(1):
            return patch(label, low, high, None, axis, "#"+bytes(tile.getpixel((0, 0))[:3]).hex().upper())
        return patch(label, low, high, register(tile), axis, "#FFFFFF")

    for y in range(frame.height):
        for opaque, group in groupby(range(size), key=lambda x: frame.getpixel((x, y))[3] == 255):
            if not opaque:
                continue
            run = list(group)
            a, b = run[0], run[-1]+1
            x0, x1 = a/32-half, b/32-half
            tile = frame.crop((a, y, b, y+1))
            label = f"{state} {a} {y}"
            if state == "rock06":
                peak, cx, cy = stone(a, y)
                height = peak*(.45+.55/(1+abs(cy-y)*.2))
                y0, y1 = half-(y+1)/32, half-y/32
                foot = height*.68
                parts.append(surface(label+" base", (x0, y0, 0), (x1, y1, foot), "XY", tile))
                face = surface(label+" fracture", (x0, y0, foot), (x1, y1, height), "XY", tile)
                face["shape"] = "WedgeY" if y >= cy else "WedgeYReverse"
                parts.append(face)
            else:
                if state == "treestump":
                    depth = min(.165, .065+.009*len(run))
                    centre = 0
                else:
                    depth = .028+.011*len(run)
                    centre = .018*((a//4)%3-1)
                parts.append(surface(label, (x0, centre-depth, (bottom-y-1)/32),
                                     (x1, centre+depth, (bottom-y)/32), "XZ", tile))
    for part in parts:
        if part.get("surface") is None:
            part.pop("surface")
            part.pop("surfaceAxis")
    return parts


def main(check):
    cache, models, credits = {}, [], set()

    def register(tile):
        data = bm.surfaces.png_bytes(tile)
        if data not in cache:
            index = 35710+len(cache)
            assert index <= 35799
            uid = f"CMU3DPlanetGroundcoverSurface{index}"
            path = TEXTURES/(uid+".png")
            emit(path, data, check)
            cache[data] = dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                               texture="/"+path.relative_to(RESOURCES).as_posix())
        return cache[data]["id"]

    chunks = re.split(r"(?m)(?=^- type: cmu3DModel$)", WORLD.read_text(encoding="utf8"))
    for i, chunk in enumerate(chunks):
        if not chunk.startswith("- type: cmu3DModel"):
            continue
        model, = yaml.safe_load(chunk)
        proto = model.get("referencePrototype")
        if proto not in STATES:
            continue
        state = STATES[proto]
        assert model["referenceState"] == state and model["sourcePrototypes"] == [proto]
        source = bm.resource_file(model["referenceRsi"])
        meta = json.loads((source/"meta.json").read_bytes())
        credits.add(f"{model['referenceRsi']} {state} {meta['license']} {meta['copyright']}")
        frame = Image.open(source/(state+".png")).convert("RGBA")
        model.update(parts=geometry(frame, state, register),
                     description="Source-coloured solid runs and separate ground shadow. Hidden depth and stone facets inferred.")
        chunks[i] = yaml.safe_dump([model], sort_keys=False, width=110)
        models.append(model)
    assert len(models) == 3
    emit(WORLD, "".join(chunks).encode(), check)
    emit(OUT, yaml.safe_dump(list(cache.values()), sort_keys=False).encode(), check)
    emit(TEXTURES/"LICENSE.txt", ("Original runs and ground shadows.\n"+"\n".join(sorted(credits))+"\n").encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(models), "models,", len(cache), "surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
