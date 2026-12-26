"""Charon's Crucible mushroom clusters and unlit floor plants."""
import argparse
import json
import re

import yaml
from PIL import Image

import build_models as bm
from author_planet_charon_grass import RSI, PREFIX
from author_planet_terrain_flora import RESOURCES, emit, patch

WORLD = bm.WORLD_SOURCE / "planet_charon_fungi.yml"
ART = bm.WORLD_SOURCE / "planet_charon_fungi_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonFungi"


def relief(image):
    colors = {(x,y):image.getpixel((x,y)) for x in range(32) for y in range(32)}
    assert {p[3] for p in colors.values()} == {0,255}
    body = {k for k,p in colors.items() if p[3]}
    def brightness(k):
        r,g,b,_ = colors[k]
        return 2*r+4*g+b
    levels = sorted({brightness(k) for k in body})
    layers = [Image.new("RGBA",image.size) for _ in range(4)]
    for x,y in body:
        # The bottom edge of each distinct stalk sits below the cap outline.
        v = brightness((x,y))
        if (x,y+1) not in body and v <= levels[len(levels)//2]:
            j = 0
        elif v <= levels[2]:
            j = 1
        elif v < levels[-3]:
            j = 2
        else:
            j = 3
        layers[j].putpixel((x,y),colors[x,y])
    assert all(im.getbbox() for im in layers)
    return layers


def generate(check):
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    art, models = [], []
    for color,variants in (("Orange",(1,3,4,6,7)),("Purple",range(1,9))):
        for i in variants:
            state = f"{color[0].lower()}_mushroom_{i}"
            name = f"{color}Mushroom{i}"
            proto = PREFIX + name
            image = Image.open(source/(state+".png")).convert("RGBA")
            assert {"name":state} in meta["states"] and image.size == (32,32)
            parts = []
            for j,band in enumerate(relief(image)):
                slot = 26080 + len(art)
                if slot in occupied:
                    raise ValueError(f"Unavailable fungal surface {slot}")
                surface = f"CMU3DPlanetCharonFungiSurface{slot}"
                file = FOLDER/(surface+".png")
                emit(file,bm.surfaces.png_bytes(band),check)
                art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                                texture="/"+file.relative_to(RESOURCES).as_posix()))
                label = ("Stalk foot","Cap rim","Cap body","Cap highlight")[j]
                high = (.014,.092,.165,.215)[j]
                parts.append(patch(label,(-.5,-.5,.01),(.5,.5,high),surface,"XY","#FFFFFF"))
            models.append(dict(type="cmu3DModel",id="CMU3DPlanetCharon"+name,
                               label=f"Charon's Crucible {color.lower()} mushrooms {i}",status="draft",
                               sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,
                               referenceState=state,sourceDirections=1,
                               description="Stalk foot and cap relief inferred from the source outline and shading.",
                               parts=parts))
    for name,state,shadow in (
            ("ChilliBushNoLight","chilli_bush_5",28),
            ("ChilliBushNoLightChilliBush1","chilli_bush_6",28),
            ("CupPlant1","cup_plant_1",28), ("CupPlant2","cup_plant_2",28),
            ("LeafyBush1","leafybush_1",40), ("LeafyBush2","leafybush_2",40), ("LeafyBush3","leafybush_3",40)):
        proto = PREFIX + name
        image = Image.open(source/(state+".png")).convert("RGBA")
        assert {"name":state} in meta["states"] and image.size == (32,32)
        bands = [Image.new("RGBA",image.size) for _ in range(4)]
        for y in range(32):
            for x in range(32):
                r,g,b,alpha = image.getpixel((x,y))
                if alpha == 0:
                    continue
                if alpha == shadow:
                    assert (r,g,b) == (0,0,0)
                    layer = 0
                else:
                    assert alpha == 255
                    layer = 1 if y >= 23 else 2 if y >= 17 else 3
                bands[layer].putpixel((x,y),(r,g,b,255))
        parts = []
        for j,band in enumerate(bands):
            assert band.getbbox(), (state,j)
            slot = 26080 + len(art)
            if slot in occupied:
                raise ValueError(f"Unavailable plant surface {slot}")
            surface = f"CMU3DPlanetCharonFungiSurface{slot}"
            file = FOLDER/(surface+".png")
            emit(file,bm.surfaces.png_bytes(band),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                            texture="/"+file.relative_to(RESOURCES).as_posix()))
            label = ("Ground shadow","Root leaves","Middle leaves","Crown")[j]
            high = (.014,.07,.135,.185 if name.startswith("Chilli") else .255)[j]
            part = patch(label,(-.5,-.5,.012 if not j else .016),(.5,.5,high),surface,"XY",
                         "#FFFFFF" if j else f"#FFFFFF{shadow:02X}")
            if not j:
                part["singleSided"] = True
            parts.append(part)
        models.append(dict(type="cmu3DModel",id="CMU3DPlanetCharon"+name,
                           label=f"Charon's Crucible {state.replace('_',' ')}",status="draft",
                           sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,
                           referenceState=state,sourceDirections=1,
                           description="Unlit plant relief with original leaf rows and cast shadow.",parts=parts))
    for file,data in ((WORLD,models),(ART,art)):
        emit(file,yaml.safe_dump(data,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",(f"{RSI} ({meta['license']})\n{meta['copyright']}\n"
            "Mushroom and plant textures separate stalks, caps, leaves and shadows. "
            "The derivatives retain the source license.\n").encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in models:
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(bm.validate_model(m)),check)
    print(len(models),len(art))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
