"""Rebuild the Hybrisa mesh with crossed steel bars and the RSI's faint shadow."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

NAME = "CMU3DInheritedStructureRMCCatwalkHybrisaCloud"
WORLD = bm.WORLD_SOURCE / "garrison_inherited_structure_cloud.yml"
ART = bm.WORLD_SOURCE / "planet_hybrisa_mesh_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetHybrisaMesh"
RSI = "_RMC14/Structures/catwalk.rsi"


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert {"name": "solidgrate1"} in meta["states"]
    image = Image.open(folder / "solidgrate1.png").convert("RGBA")
    assert image.size == (32, 32)
    taken = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    art, parts = [], []

    def surface(suffix, crop):
        index = 27385 + len(art)
        if index in taken or index > 27387:
            raise ValueError(f"Unavailable mesh surface {index}")
        name = "CMU3DPlanetHybrisaMesh" + suffix
        path = FOLDER / (name + ".png")
        emit(path, bm.surfaces.png_bytes(crop), check)
        art.append(dict(type="cmu3DSurface", id=name, atlasIndex=index,
                        texture="/" + path.relative_to(RESOURCES).as_posix()))
        return name

    # All openings have the same 28/255 black shadow. One exterior face
    # beneath the bars avoids applying that alpha twice through each opening.
    for y in range(32):
        for x in range(32):
            if x % 3 != 1 and y % 3 != 1:
                assert image.getpixel((x, y)) == (0, 0, 0, 28)
    shadow = image.crop((0, 0, 1, 1))
    shadow.putalpha(255)
    part = patch("Mesh shadow", (-.5,-.5,.007), (.5,.5,.009),
                 surface("Shadow", shadow), "XY", "#FFFFFF1C")
    part["singleSided"] = True
    parts.append(part)
    # Intersections use the darker texel on the upper crossbar.
    for along_x in (False, True):
        sid = None
        for n in range(1, 32, 3):
            rect = (0,n,32,n+1) if along_x else (n,0,n+1,32)
            crop = image.crop(rect)
            assert crop.getchannel("A").getextrema() == (255,255)
            if sid is None:
                sid = surface("Crossbar" if along_x else "Rail", crop)
                reference = crop.tobytes()
            assert reference == crop.tobytes()
            left, top, right, bottom = rect
            parts.append(patch(("Crossbar " if along_x else "Rail ") + str(n),
                               (left/32-.5,.5-bottom/32,.018 if along_x else .009),
                               (right/32-.5,.5-top/32,.027 if along_x else .018),
                               sid,"XY","#FFFFFF"))
    model = dict(type="cmu3DModel",id=NAME,label="Hybrisa metal mesh",status="draft",
                 sourcePrototypes=["RMCCatwalkHybrisa"],referencePrototype="RMCCatwalkHybrisa",
                 referenceRsi="/Textures/"+RSI,referenceState="solidgrate1",sourceDirections=1,
                 placement="floor",useEntityRotation=True,parts=parts,
                 description="Original crossed steel grate above its translucent source shadow.")
    entry = yaml.safe_dump([model],sort_keys=False)
    raw,count = re.subn(r"(?m)^- type: cmu3DModel\n  id: "+NAME+r"\n(?:  [^\n]*\n)*",entry,
                        WORLD.read_text(encoding="utf8"))
    if count != 1:
        raise ValueError("Expected one canonical solidgrate1 model")
    emit(WORLD,raw.encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",f"{RSI} / solidgrate1 ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(bm.OUTPUT/(NAME+".glb"),bm.glb_bytes(bm.validate_model(model)),check)
    print(len(parts),"parts",len(art),"surfaces")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
