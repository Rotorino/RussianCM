"""Model Charon's Crucible grass as shaded clumps with the original translucent footprint."""
import argparse
import json
import re

import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

RSI = "CMU14/Structures/CharonsCrucible/alien_flora.rsi"
PREFIX = "CMUCharonsCrucibleFloraAlien"
WORLD = bm.WORLD_SOURCE / "planet_charon_grass.yml"
ART = bm.WORLD_SOURCE / "planet_charon_grass_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonGrass"


def generate(check):
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    assert meta["size"] == dict(x=32,y=32)
    art, models = [], []
    for kind,count,height in (("bluegrass",4,.26),("fullgrass",3,.21),("sparsegrass",3,.145)):
        for i in range(1,count+1):
            state = f"{kind}_{i}"
            proto = PREFIX + kind.capitalize() + str(i)
            image = Image.open(source/(state+".png")).convert("RGBA")
            assert {"name":state} in meta["states"] and image.size == (32,32)
            shadow = 28 if kind=="bluegrass" else 47
            rgb = [image.getpixel((x,y)) for y in range(32) for x in range(32)]
            assert {a for _,_,_,a in rgb} == {0,shadow,255}
            assert all(p[:3]==(0,0,0) for p in rgb if p[3]==shadow)
            def value(p):
                return 2*p[0]+4*p[1]+p[2]
            colors = sorted(value(p) for p in rgb if p[3]==255)
            limits = [colors[len(colors)*j//3] for j in (1,2)]
            bands = [Image.new("RGBA",(32,32)) for _ in range(4)]
            for n,p in enumerate(rgb):
                if p[3]:
                    layer = 0 if p[3]==shadow else 1+sum(value(p)>v for v in limits)
                    bands[layer].putpixel((n%32,n//32),(*p[:3],255))
            parts = []
            for j,band in enumerate(bands):
                slot = 26040 + len(art)
                if slot in occupied:
                    raise ValueError(f"Unavailable grass surface {slot}")
                assert band.getbbox()
                surface = f"CMU3DPlanetCharonGrassSurface{slot}"
                file = FOLDER/(surface+".png")
                emit(file,bm.surfaces.png_bytes(band),check)
                art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                                texture="/"+file.relative_to(RESOURCES).as_posix()))
                name = ("Ground shadow","Low blades","Middle blades","Bright tips")[j]
                low,high = (.012,.014) if j==0 else (.016,height*(.4,.7,1)[j-1])
                part = patch(name,(-.5,-.5,low),(.5,.5,high),surface,"XY",
                             "#FFFFFF" if j else f"#FFFFFF{shadow:02X}")
                if not j:
                    part["singleSided"] = True
                parts.append(part)
            models.append(dict(type="cmu3DModel",id=f"CMU3DPlanetCharon{kind.capitalize()}{i}",
                               label=f"Charon's Crucible {kind} {i}",status="draft",sourcePrototypes=[proto],
                               referencePrototype=proto,referenceRsi=RSI,referenceState=state,sourceDirections=1,
                               description="Blade relief inferred from source shading. Preserve the original shadow opacity.",
                               parts=parts))
    for file,data in ((WORLD,models),(ART,art)):
        emit(file,yaml.safe_dump(data,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",(f"{RSI} ({meta['license']})\n{meta['copyright']}\n"
            "Grass models and textures separate the original translucent shadows and blade colors. "
            "The derivatives retain the source license.\n").encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in models:
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(bm.validate_model(m)),check)
    print(len(models),len(art))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
