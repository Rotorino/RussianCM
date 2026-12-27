"""Ashrose trees, bare trunk and stumps on Charon's Crucible."""
import argparse
import json
import re

from PIL import Image
import yaml
import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

WORLD = bm.WORLD_SOURCE / "planet_charon_trees.yml"
ART = bm.WORLD_SOURCE / "planet_charon_trees_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonTrees"
RSI = "CMU14/Structures/CharonsCrucible/alien_tree.rsi"
PREFIX = "CMUCharonsCrucibleFloraTreeAlienTree"


def generate(check):
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    assert meta["size"] == dict(x=96,y=128)
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    art, models = [], []
    for index in range(1,9):
        state = f"tree{index}"
        proto = PREFIX + str(index)
        image = Image.open(source/(state+".png")).convert("RGBA")
        assert {"name":state} in meta["states"] and image.size == (96,128)
        assert image.getbbox()[3] == 128 and set(image.getchannel("A").tobytes()) <= {0,33,255}
        parts = []
        for y in range(4):
            for x in range(3):
                tile = image.crop((x*32,y*32,x*32+32,y*32+32))
                if not tile.getbbox():
                    continue
                bands = [Image.new("RGBA",(32,32)) for _ in range(4)]
                for j in range(32):
                    for i in range(32):
                        r,g,b,a = tile.getpixel((i,j))
                        if not a:
                            continue
                        # A warm rose crown, shaded bark and raised bark ridges.
                        band = 3 if a<255 else 2 if r-g>=8 else 1 if r>=41 else 0
                        bands[band].putpixel((i,j),(r,g,b,255))
                for k,band in enumerate(bands):
                    if not band.getbbox():
                        continue
                    slot = 26200+len(art)
                    if slot in occupied or slot >= 26500:
                        raise ValueError(f"Unavailable Ashrose surface {slot}")
                    surface = f"CMU3DPlanetAshroseSurface{slot}"
                    file = FOLDER/(surface+".png")
                    emit(file,bm.surfaces.png_bytes(band),check)
                    art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                                    texture="/"+file.relative_to(RESOURCES).as_posix()))
                    # Depth is measured about the midpoint of the original trunk fixture.
                    radius = (.135,.19,.335,.095)[k]
                    if y==3:
                        radius = (.185,.24,.215,.095)[k]
                    if x!=1:
                        radius *= .67
                    label = ("Bark","Ridge","Crown","Fine edge")[k]
                    part = patch(f"{label} {x} {y}",(x-1.5,-.2-radius,3-y),
                                 (x-.5,-.2+radius,4-y),surface,"XZ",
                                 "#FFFFFF21" if k==3 else "#FFFFFF")
                    if k==3:
                        part["singleSided"] = True
                    parts.append(part)
        models.append(dict(type="cmu3DModel",id=f"CMU3DPlanetAshrose{index}",status="draft",
                           label=f"Charon’s Crucible Ashrose {index}",sourcePrototypes=[proto],
                           referencePrototype=proto,referenceRsi=RSI,referenceState=state,sourceDirections=1,
                           description="Source-aligned bark, ridges and rose foliage with depth inferred around the trunk fixture.",
                           parts=parts))
    for file,data in ((WORLD,models),(ART,art)):
        emit(file,yaml.safe_dump(data,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",(f"{RSI} ({meta['license']})\n{meta['copyright']}\n"
         "Ashrose models separate the original bark and foliage colors and preserve edge opacity. "
         "Derivatives retain the source license.\n").encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in models:
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(bm.validate_model(m)),check)
    print(len(models),len(art),[len(m["parts"]) for m in models])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
