"""Combine the original head crops with painted leaves, rooted stems and fractional shadows."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import ART, RESOURCES, emit, patch, vec

RSI = "Decals/Flora/flora_flowers.rsi"
OUT = ART.with_name("planet_existing_flowers_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetExistingFlowers"
FILES = ("garrison_flowers.yml", "planet_shrubs.yml")


# Same bloom grouping as author_flowers.py without its machinery imports.
def box(points):
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points) + 1, max(p[1] for p in points) + 1]


def components(mask):
    todo = {(int(x), int(y)) for y, x in np.argwhere(mask)}
    result = []
    while todo:
        queue = [min(todo, key=lambda p: (p[1], p[0]))]
        todo.remove(queue[0])
        group = []
        while queue:
            x, y = queue.pop()
            group.append((x, y))
            neighbors = {(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & todo
            queue.extend(sorted(neighbors))
            todo -= neighbors
        result.append(sorted(group, key=lambda p: (p[1], p[0])))
    return result


def split_touching_blooms(group):
    """Separate two adjacent source heads without replacing their pixel arrangement."""
    x0, y0, x1, y1 = box(group)
    if x1 - x0 <= 6 and y1 - y0 <= 5:
        return [group]
    axis = 0 if (x1 - x0) / 6 > (y1 - y0) / 5 else 1
    low, high = (x0, x1) if axis == 0 else (y0, y1)
    middle = (low + high) // 2
    cut = min(range(max(low + 1, middle - 1), min(high, middle + 2)),
              key=lambda at: (sum(p[axis] == at for p in group), abs(at - middle)))
    first, second = [p for p in group if p[axis] < cut], [p for p in group if p[axis] >= cut]
    assert first and second
    return split_touching_blooms(first) + split_touching_blooms(second)


def color(rgb):
    return '#' + ''.join(f'{int(value):02X}' for value in rgb[:3])


def cluster(image, register):
    rgba = np.asarray(image)
    r, g, b, alpha = rgba.astype(int).transpose(2, 0, 1)
    petals = (alpha == 255) & (((r > 100) & (g < r*1.2)) | ((b > 120) & (b > g*1.05)))
    roots = rgba.copy()
    roots[:, :, 3][petals] = 0
    parts = [patch("Foliage and cast shadow", (-.5, -.5, .012), (.5, .5, .014),
                   register(Image.fromarray(roots)), "XY", "#FFFFFF")]
    for i, group in enumerate(components((alpha == 255) & ~petals)):
        # Retain raised leaves inside the opaque green footprint.
        x, y = max(group, key=lambda xy: int(g[xy[1], xy[0]]))
        parts.append(dict(label=f"leaf {i}", shape="WedgeY" if i%2 else "WedgeYReverse",
                          min=vec(((x-16)/32, (15-y)/32, .01)),
                          max=vec(((x-15)/32, (16-y)/32, .035+.003*min(14, len(group)))),
                          color=color(rgba[y, x])))
    blooms = [part for group in components(petals) for part in split_touching_blooms(group)]
    greens = np.argwhere((alpha == 255) & ~petals)
    for i, group in enumerate(blooms):
        a, b, c, d = box(group)
        height = .11+min(.095, len(group)*.008)
        x, y = min(group, key=lambda p: (2*p[0]+1-a-c)**2+(2*p[1]+1-b-d)**2)
        v, u = min(greens, key=lambda p: (p[1]-x)**2+(p[0]-y)**2)
        cx, cy = (x-15.5)/32, (15.5-y)/32
        parts.append(dict(label=f"stem {i}", shape="CylinderZ", color=color(rgba[v, u]),
                          min=vec((cx-.007, cy-.007, 0)), max=vec((cx+.007, cy+.007, height))))
        parts.append(dict(label=f"bud {i}", shape="Ellipsoid", color=color(rgba[y, x]),
                          min=vec((cx-.015, cy-.015, height-.016)),
                          max=vec((cx+.015, cy+.015, height+.019))))
        if len(group) > 1:
            crop = rgba[b:d, a:c].copy()
            crop[:, :, 3] = 0
            for px, py in group:
                crop[py-b, px-a, 3] = 255
            parts.append(patch(f"petals {i}", ((a-16)/32, (16-d)/32, height+.017),
                               ((c-16)/32, (16-b)/32, height+.020),
                               register(Image.fromarray(crop)), "XY", "#FFFFFF"))
    return parts


def main(check):
    rows, models, cache = [], [], {}
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    for row in yaml.safe_load(ART.with_name("garrison_flowers_art.yml").read_bytes()):
        tile = Image.open(RESOURCES/row["texture"].lstrip("/")).convert("RGBA")
        cache[tile.size, tile.tobytes()] = row["id"]

    def register(tile):
        key = tile.size, tile.tobytes()
        if key not in cache:
            index = 33605+len(rows)
            assert index <= 33699
            uid = f"CMU3DPlanetGroundcoverSurface{index}"
            path = TEXTURES/(uid+".png")
            emit(path, bm.surfaces.png_bytes(tile), check)
            rows.append(dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                             texture="/"+path.relative_to(RESOURCES).as_posix()))
            cache[key] = uid
        return cache[key]

    for name in FILES:
        path = ART.with_name(name)
        chunks = re.split(r"(?m)(?=^- type: cmu3DModel$)", path.read_text(encoding="utf8"))
        for i, chunk in enumerate(chunks):
            if RSI not in chunk:
                continue
            model, = yaml.safe_load(chunk)
            state = model["referenceState"]
            frame = Image.open(source/(state+".png")).convert("RGBA")
            model.update(parts=cluster(frame, register),
                         description="Original flower heads on rooted stems. Source leaves and shadows retain fractional coverage. Height and thickness inferred.")
            chunks[i] = yaml.safe_dump([model], sort_keys=False, width=110)
            models.append(model)
        if name == FILES[0]:
            chunks[0] = "# Rebuilt with author_planet_existing_flowers.py using the original flower head crops.\n"
        emit(path, "".join(chunks).encode(), check)
    assert len(models) == 10
    emit(OUT, yaml.safe_dump(rows, sort_keys=False).encode(), check)
    credit = f"{RSI} {meta['license']} {meta['copyright']}\nSeparated leaf, shadow and flower head masks.\n"
    emit(TEXTURES/"LICENSE.txt", credit.encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(models), "models,", len(rows), "new surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
