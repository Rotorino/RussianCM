"""Rebuild the three existing jungle grass bindings and their directional poses."""
import argparse
import json
import re

import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import ART, RESOURCES, emit, patch, vec

RSI = "_RMC14/Structures/Flora/tallgrass.rsi"
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetJungleGrass"
OUT = ART.with_name("planet_jungle_grass_art.yml")
POSES = ART.with_name("planet_jungle_grass.yml")
TINT = "#64AA6E"


def clump(frame, register):
    # The rising, folded leaves carry every painted texel. Individual culms
    # rise from highlights within the same footprint, including along fringes.
    parts = []
    for y in range(0, 32, 8):
        for x in range(0, 32, 8):
            tile = frame.crop((x, y, x+8, y+8))
            if not tile.getbbox():
                continue
            height = .29 + .14 * sum(tile.getchannel("A").tobytes()) / (64*255)
            leaf = patch("leaf fan", (x/32-.5, .5-(y+8)/32, 0),
                         ((x+8)/32-.5, .5-y/32, height), register(tile), "XY", "#FFFFFF")
            leaf["shape"] = "WedgeY" if (x//8+y//8)%2 else "WedgeYReverse"
            parts.append(leaf)
            for dy in range(0, 8, 4):
                for dx in (0, 3, 6):
                    area = [(u, v) for v in range(y+dy, y+dy+4)
                            for u in range(x+dx, x+min(dx+3, 8)) if frame.getpixel((u, v))[3]]
                    if not area:
                        continue
                    u, v = max(area, key=lambda pos: sum(frame.getpixel(pos)[:3]))
                    rgb = frame.getpixel((u, v))[:3]
                    tip = .46 + .2*len(area)/12 + .18*max(rgb)/170
                    parts.append(dict(label="blade", min=vec((u/32-.5, .5-(v+1)/32, 0)),
                                      max=vec(((u+1)/32-.5, .5-v/32, tip)),
                                      shape="WedgeY" if (u+v)%2 else "WedgeYReverse",
                                      color="#" + bytes(rgb).hex().upper()))
    return parts


def main(check):
    source = bm.resource_file(RSI)
    meta = json.loads((source / "meta.json").read_text())
    rows, poses, revised = [], [], {}

    def register(tile):
        index = 32313 + len(rows)
        assert index <= 32456
        uid = f"CMU3DPlanetJungleGrassSurface{index}"
        path = TEXTURES / (uid + ".png")
        emit(path, bm.surfaces.png_bytes(tile), check)
        rows.append(dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                         texture="/" + path.relative_to(RESOURCES).as_posix()))
        return uid

    for suffix, state in (("", "tallgrass"), ("Sides", "tallgrass_sides"), ("Corner", "tallgrass_corner")):
        proto = "RMCGrassTall" + suffix + "Jungle"
        uid = "CMU3DTallJungleGrass" + suffix.removesuffix("s")
        sheet = Image.open(source / (state+".png")).convert("RGBA")
        directions = next(s.get("directions", 1) for s in meta["states"] if s["name"] == state)
        ids = [uid + (str(d) if d else "") for d in range(directions)]
        for d, name in enumerate(ids):
            x, y = 32*(d%2), 32*(d//2)
            frame = sheet.crop((x, y, x+32, y+32))
            frame.putdata([tuple(round(a*b/255) for a, b in zip(pixel, bytes.fromhex(TINT[1:]+"FF")))
                           for pixel in (frame.getpixel((u, v)) for v in range(32) for u in range(32))])
            model = dict(type="cmu3DModel", id=name, label=f"Jungle grass {suffix} frame {d}",
                         sourcePrototypes=[] if d else [proto], referencePrototype=proto,
                         referenceRsi=RSI, referenceState=state, sourceDirections=directions,
                         referenceTint=TINT, bakedSpriteTint=TINT, status="draft",
                         description="Original tinted grass footprint. Blade heights inferred. Live over-mob overlay remains separate.",
                         parts=clump(frame, register))
            if directions == 4:
                model.update(referenceDirection=d, directionalModels=ids.copy(), sourceCardinalFacings=[0]*4)
            if d:
                poses.append(model)
            else:
                revised[name] = model

    credits = {f"{RSI} {meta['license']} {meta['copyright']}\nTinted and sliced for 3D leaf fans."}
    emit(POSES, yaml.safe_dump(poses, sort_keys=False, width=110).encode(), check)
    found = set()
    for file in ("garrison_environment.yml", "garrison_outdoors.yml"):
        path = ART.with_name(file)
        chunks = re.split(r"(?m)(?=^- type: cmu3DModel$)", path.read_text(encoding="utf-8"))
        for i, chunk in enumerate(chunks):
            binding = re.search(r"(?m)^  id: (\w+)$", chunk)
            if not binding or binding[1] not in revised:
                continue
            previous, = yaml.safe_load(chunk)
            model = revised[binding[1]]
            assert previous["sourcePrototypes"] == model["sourcePrototypes"]
            model["label"] = previous["label"]
            chunks[i] = yaml.safe_dump([model], sort_keys=False, width=110)
            found.add(binding[1])
        emit(path, "".join(chunks).encode(), check)
    assert found == revised.keys()
    emit(OUT, yaml.safe_dump(rows, sort_keys=False).encode(), check)
    emit(TEXTURES / "LICENSE.txt", ("\n\n".join(sorted(credits)) + "\n").encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in [*revised.values(), *poses]:
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(revised), "jungle grass bindings,", len(rows), "new surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
