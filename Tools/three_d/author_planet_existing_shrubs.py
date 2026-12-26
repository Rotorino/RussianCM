"""Rebuild the original bush bindings with source-coloured foliage and solid branch volumes."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import ART, RESOURCES, emit, patch, vec

RSI = "Decals/Flora/flora_bushes.rsi"
FILES = ("garrison_stemmed_shrubs.yml", "garrison_low_bushes.yml",
         "garrison_foliage_sprigs.yml", "garrison_remaining_bushes.yml")
OUT = ART.with_name("planet_existing_shrubs_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetExistingShrubs"
SLOTS = (*range(27873, 28127), *range(34817, 35000), *range(31861, 32000))


def foliage(image, state, register):
    # Branches and dense clumps thicken toward the centre. The shadow fringe
    # stays thin. Keep each strip on the original texel grid for glowshrooms.
    left, top, right, bottom = image.getbbox()
    opaque = image.getchannel("A").point(lambda a: 255 if a == 255 else 0)
    width = right-left
    radius = .38 if state[4] in "abcklm" else .24
    parts = []
    for row in range(4):
        for col in range(4):
            x = left + width*col//4
            y = top + (bottom-top)*row//4
            box = (x, y, left + width*(col+1)//4, top + (bottom-top)*(row+1)//4)
            bounds = image.crop(box).getbbox()
            if not bounds:
                continue
            a, b, c, d = (v+offset for v, offset in zip(bounds, (x, y, x, y)))
            tile = image.crop((a, b, c, d))
            density = tile.getchannel("A").histogram()[255] / (tile.width*tile.height)
            lateral = abs((a+c-left-right)/width)
            depth = radius * (1-.65*lateral) * (.22+.78*density) if density else .012
            face = -depth * (.9+.1*((a+b)%3))
            back = depth * .55
            parts.append(patch(f"leaf cluster {row*4+col}", ((a-16)/32, face, (bottom-d)/32),
                               ((c-16)/32, back, (bottom-b)/32), register(tile), "XZ", "#FFFFFF"))

            # Fit solid stems only behind fully opaque runs, leaving every
            # open gap and partially painted pixel free of opaque backing.
            for u in range(a, c):
                start = None
                for v in range(b, d+1):
                    if v < d and opaque.getpixel((u, v)):
                        if start is None:
                            start = v
                        continue
                    if start is not None and v-start >= 3:
                        rgb = image.getpixel((u, (start+v)//2))[:3]
                        parts.append(dict(label=f"stem {u} {start}", shape="CylinderZ",
                                          min=vec(((u-16)/32, back-.015625, (bottom-v)/32)),
                                          max=vec(((u-15)/32, depth*1.16, (bottom-start)/32)),
                                          color="#"+bytes(rgb).hex().upper()))
                    start = None
    assert len(parts) <= 128
    return parts


def main(check):
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    rows, models = {}, []

    def register(tile):
        data = bm.surfaces.png_bytes(tile)
        if data not in rows:
            index = SLOTS[len(rows)]
            uid = f"CMU3DPlanetShrubsSurface{index}"
            path = TEXTURES / (uid+".png")
            emit(path, data, check)
            rows[data] = dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                              texture="/"+path.relative_to(RESOURCES).as_posix())
        return rows[data]["id"]

    for name in FILES:
        path = ART.with_name(name)
        chunks = re.split(r"(?m)(?=^- type: cmu3DModel$)", path.read_text(encoding="utf-8"))
        for i, chunk in enumerate(chunks):
            if not chunk.startswith("- type: cmu3DModel"):
                continue
            model, = yaml.safe_load(chunk)
            if model.get("referenceRsi") != RSI:
                continue
            state = model["referenceState"]
            image = Image.open(source/(state+".png")).convert("RGBA")
            model.update(description="Source leaf clusters with opaque stem cores. Depth inferred from clump density.",
                         parts=foliage(image, state, register))
            models.append(model)
            chunks[i] = yaml.safe_dump([model], sort_keys=False, width=110)
        emit(path, "".join(chunks).encode(), check)
    assert len(models) == 33
    emit(OUT, yaml.safe_dump(list(rows.values()), sort_keys=False).encode(), check)
    credit = f"{RSI} {meta['license']} {meta['copyright']}\nCropped for foliage volumes and sampled for stems.\n"
    emit(TEXTURES/"LICENSE.txt", credit.encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(models), "models,", len(rows), "surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
