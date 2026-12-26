"""Rebuild the three large RMC jungle bushes from their own 64px leaf silhouettes."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import ART, RESOURCES, emit, patch, vec

WORLD = ART.with_name("garrison_jungle_bushes.yml")
OUT = ART.with_name("planet_jungle_bush_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetJungleBush"
RSI = "_RMC14/Structures/Flora/bush.rsi"


def cores(tile):
    """Pack opaque leaf interiors only. Keep the spaces between leaves clear."""
    mask = np.asarray(tile)[:, :, 3] == 255
    for _ in range(2):
        best = 0
        for y0 in range(tile.height):
            line = mask[y0].copy()
            for y1 in range(y0+1, tile.height+1):
                line &= mask[y1-1]
                x0 = 0
                for x1, painted in enumerate(line, 1):
                    if not painted:
                        x0 = x1
                        continue
                    area = (x1-x0)*(y1-y0)
                    if area > best:
                        bounds = x0, y0, x1, y1
                        best = area
        if best < 4:
            return
        x0, y0, x1, y1 = bounds
        mask[y0:y1, x0:x1] = False
        yield bounds


def canopy(frame, surface):
    left, top, right, bottom = frame.getbbox()
    parts = []
    for row in range(7):
        for col in range(6):
            x = left+(right-left)*col//6
            y = top+(bottom-top)*row//7
            cell = frame.crop((x, y, left+(right-left)*(col+1)//6, top+(bottom-top)*(row+1)//7))
            bounds = cell.getbbox()
            if not bounds:
                continue
            tile = cell.crop(bounds)
            a, b, c, d = [u+offset for u, offset in zip(bounds, (x, y, x, y))]
            # Compact basal roots, broad middle whorl, thinner curling tips.
            density = tile.getchannel("A").histogram()[255]/(tile.width*tile.height)
            lateral = abs(a+c-64)/64
            height = (bottom-(b+d)/2)/(bottom-top)
            spread = (.25+.75*4*height*(1-height))*(1-lateral)
            depth = .035+.35*spread*(.4+.6*density)
            label = f"leaf cluster {row*6+col}"
            parts.append(patch(label, ((a-32)/32, -depth, (bottom-d)/32),
                               ((c-32)/32, .45*depth, (bottom-b)/32), surface(tile), "XZ", "#FFFFFF"))
            for x0, y0, x1, y1 in cores(tile):
                rgb = tile.getpixel(((x0+x1)//2, (y0+y1)//2))[:3]
                parts.append(dict(label=f"leaf rib {a+x0} {b+y0}", shape="Ellipsoid",
                                  min=vec(((a+x0-32)/32, 0, (bottom-b-y1)/32)),
                                  max=vec(((a+x1-32)/32, depth*1.18, (bottom-b-y0)/32)),
                                  color="#"+bytes(rgb).hex().upper()))
    return parts


def main(check):
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    rows = []

    def register(tile):
        index = 29268+len(rows)
        assert index <= 29399
        uid = f"CMU3DPlanetJungleBushSurface{index}"
        path = TEXTURES/(uid+".png")
        emit(path, bm.surfaces.png_bytes(tile), check)
        rows.append(dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                         texture="/"+path.relative_to(RESOURCES).as_posix()))
        return uid

    original = WORLD.read_text(encoding="utf8")
    models = yaml.safe_load(original)
    assert len(models) == 3
    for model in models:
        assert model["referenceRsi"] == RSI
        state = model["referenceState"]
        assert model["sourcePrototypes"] == ["RMCBushJungle"+state[-1]]
        image = Image.open(source/(state+".png")).convert("RGBA")
        assert image.size == (64, 64)
        model.update(parts=canopy(image, register),
                     description="Original leaf clusters with solid ribs inside opaque runs. Rooted at lowest painted row. Depth inferred from leaf density.")
    header = "# Jungle bushes from the original RSI. Attribution in PlanetJungleBush/LICENSE.txt.\n"
    emit(WORLD, (header+yaml.safe_dump(models, sort_keys=False, width=110)).encode(), check)
    emit(OUT, yaml.safe_dump(rows, sort_keys=False).encode(), check)
    credit = f"{RSI} {meta['license']} {meta['copyright']}\nOriginal frames cropped for foliage and sampled for ribs.\n"
    emit(TEXTURES/"LICENSE.txt", credit.encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(models), "models,", len(rows), "surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
