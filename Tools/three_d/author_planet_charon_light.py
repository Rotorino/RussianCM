"""Charon's Crucible luminous chilli bushes and bulbs."""
import argparse
import json
import re

import yaml
from PIL import Image

import build_models as bm
from author_planet_charon_grass import RSI, PREFIX
from author_planet_terrain_flora import RESOURCES, emit, patch

WORLD = bm.WORLD_SOURCE / "planet_charon_light.yml"
ART = bm.WORLD_SOURCE / "planet_charon_light_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonLight"


def generate(check):
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    art, models = [], []
    for name,state in [*((f"ChilliBush{i}",f"chilli_bush_{i}") for i in range(1,5)),
                       *((f"RedBulb{i}",f"red_bulb_{i}") for i in range(1,7))]:
        dark = state == "red_bulb_1"
        proto = PREFIX + name
        image = Image.open(source/(state+".png")).convert("RGBA")
        assert {"name":state} in meta["states"] and image.size == (32,32)
        bands = [Image.new("RGBA",image.size) for _ in range(4)]
        for y in range(32):
            for x in range(32):
                r,g,b,alpha = image.getpixel((x,y))
                if alpha == 0:
                    continue
                if alpha == 28 or (dark and alpha == 101):
                    assert (r,g,b) == (0,0,0)
                    layer = int(alpha == 101)
                else:
                    assert alpha == 255
                    layer = 1 if not dark and y >= 24 else 2 if y >= 18 else 3
                bands[layer].putpixel((x,y),(r,g,b,255))
        parts = []
        for j,band in enumerate(bands):
            assert band.getbbox(), (state,j)
            slot = 26160 + len(art)
            if slot in occupied:
                raise ValueError(f"Unavailable plant surface {slot}")
            surface = f"CMU3DPlanetCharonLightSurface{slot}"
            file = FOLDER/(surface+".png")
            emit(file,bm.surfaces.png_bytes(band),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                            texture="/"+file.relative_to(RESOURCES).as_posix()))
            shade = j == 0 or (dark and j == 1)
            label = ("Ground shadow" if shade else ("","Root leaves","Middle leaves","Crown")[j])
            if shade and j:
                label = "Contact shadow"
            high = .014 if shade else (0,.07,.135,.245)[j]
            alpha = 28 if not j else 101
            part = patch(label,(-.5,-.5,.012 if shade else .016),(.5,.5,high),surface,"XY",
                         f"#FFFFFF{alpha:02X}" if shade else "#FFFFFF")
            if shade:
                part["singleSided"] = True
            parts.append(part)
        models.append(dict(type="cmu3DModel",id="CMU3DPlanetCharon"+name,
                           label=f"Charon's Crucible {state.replace('_',' ')}",status="draft",
                           sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,
                           referenceState=state,sourceDirections=1,
                           description="Luminous plant relief with original leaf rows and cast shadow.",parts=parts))
    for file,data in ((WORLD,models),(ART,art)):
        emit(file,yaml.safe_dump(data,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",(f"{RSI} ({meta['license']})\n{meta['copyright']}\n"
            "Plant textures separate the source crowns, leaves and shadow opacities. "
            "The derivatives retain the source license.\n").encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in models:
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(bm.validate_model(m)),check)
    print(len(models),len(art))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
