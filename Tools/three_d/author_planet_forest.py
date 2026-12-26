"""Rebuild fixed and randomized broadleaf trees from the same source poses."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

from author_planet_broadleaf import main as variants
from author_planet_terrain_flora import ART, RESOURCES, bm, emit, patch, vec

FILES = ("garrison_environment.yml", "garrison_outdoors.yml")
OUT = ART.with_name("planet_broadleaf_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetBroadleaf"
SLOTS = (*range(35910, 36000), *range(36415, 36501), *range(30916, 31000),
         *range(33618, 33700), *range(30418, 30500), *range(34221, 34300), *range(29121, 29200))


def interior(tile):
    """Largest painted rectangle for a solid limb that cannot close a gap."""
    opaque = np.asarray(tile)[:, :, 3] == 255
    best = 0
    bounds = None
    for top in range(tile.height):
        run = opaque[top].copy()
        for y in range(top, tile.height):
            run &= opaque[y]
            start = 0
            for x, painted in enumerate(run):
                if not painted:
                    start = x+1
                    continue
                area = (x+1-start)*(y+1-top)
                if area > best:
                    best = area
                    bounds = start, top, x+1, y+1
    return bounds if best >= 4 else None


def tree(frame, register):
    large = frame.height == 160
    offset = 1.55 if large else .9
    width, height = frame.width/64, frame.height/64
    shadow = frame.copy()
    shadow.putalpha(frame.getchannel("A").point(lambda a: a if a < 255 else 0))
    parts = [patch("Ground shadow", (-width, offset-height, .007), (width, offset+height, .010),
                   register(shadow), "XY", "#FFFFFF")]
    body = frame.copy()
    body.putalpha(frame.getchannel("A").point(lambda a: 255 if a == 255 else 0))
    left, top, right, bottom = body.getbbox()
    for i in range(8):
        y = top+(bottom-top)*i//8
        for j in range(6):
            x = left+(right-left)*j//6
            area = body.crop((x, y, left+(right-left)*(j+1)//6, top+(bottom-top)*(i+1)//8))
            if not area.getbbox():
                continue
            a, b, c, d = area.getbbox()
            tile = area.crop((a, b, c, d))
            x0, x1 = (x+a)/32-width, (x+c)/32-width
            z0, z1 = (bottom-y-d)/32, (bottom-y-b)/32
            radius = (right-left)/64
            lateral = abs(x0+x1)/(2*radius)
            fill = tile.getchannel("A").histogram()[255]/(tile.width*tile.height)
            trunk = i >= 6
            reach = .20 if trunk else radius*(.54+.26*fill)*(1-.48*lateral)
            if i == 0:
                reach *= .62
            depth = max(.04, reach*(.5+.5*fill))
            parts.append(patch(f"foliage {i} {j}", (x0, -depth, z0), (x1, depth*.6, z1),
                               register(tile), "XZ", "#FFFFFF"))
            rect = interior(tile)
            if rect is None:
                continue
            u, v, s, t = rect
            rgb = tile.getpixel(((u+s)//2, (v+t)//2))[:3]
            parts.append(dict(label=f"limb {i} {j}", shape="CylinderZ" if trunk else "Ellipsoid",
                              min=vec((x0+u/32, 0, z1-t/32)), max=vec((x0+s/32, depth*1.22, z1-v/32)),
                              color="#"+bytes(rgb).hex().upper()))
    return parts


def main(check):
    rows, models, credits = {}, [], set()

    def register(tile):
        data = bm.surfaces.png_bytes(tile)
        if data not in rows:
            index = SLOTS[len(rows)]
            uid = f"CMU3DPlanetGroundcoverSurface{index}"
            path = TEXTURES/(uid+".png")
            emit(path, data, check)
            rows[data] = dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                              texture="/"+path.relative_to(RESOURCES).as_posix())
        return rows[data]["id"]

    stump, = [m for m in yaml.safe_load(ART.with_name("garrison_natural_final_cloud.yml").read_bytes())
              if m.get("referencePrototype") == "RMCStump1"]
    for file in FILES:
        path = ART.with_name(file)
        chunks = re.split(r"(?m)(?=^- type: cmu3DModel$)", path.read_text(encoding="utf8"))
        for i, chunk in enumerate(chunks):
            if not re.search(r"(?m)^  id: CMU3D(?:BroadleafTree\w+|BrokenTreeStump)$", chunk):
                continue
            model, = yaml.safe_load(chunk)
            source = bm.resource_file(model["referenceRsi"])
            meta = json.loads((source/"meta.json").read_bytes())
            credits.add(f"{model['referenceRsi']} {meta['license']} {meta['copyright']}")
            if model["id"] == "CMU3DBrokenTreeStump":
                assert model["referenceState"] == stump["referenceState"] and model["referenceRsi"] == stump["referenceRsi"]
                model.update(parts=stump["parts"], description=stump["description"])
            else:
                frame = Image.open(source/(model["referenceState"]+".png")).convert("RGBA")
                model.update(parts=tree(frame, register),
                             description="Source crown and bark with separate cast shadow. Depth inferred from canopy density.")
            models.append(model)
            chunks[i] = yaml.safe_dump([model], sort_keys=False, width=110)
        emit(path, "".join(chunks).encode(), check)
    assert len(models) == 13
    emit(OUT, yaml.safe_dump(list(rows.values()), sort_keys=False).encode(), check)
    emit(TEXTURES/"LICENSE.txt", ("Crown, bark and shadow crops.\n"+"\n".join(sorted(credits))+"\n").encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(models), "fixed poses,", len(rows), "new surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
    variants()
