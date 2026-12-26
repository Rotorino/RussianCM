"""Rebuild the Hybrisa lattice from its original opaque steel spans."""
import argparse
import json
import re
import yaml
from PIL import Image

import build_models as bm
from author_planet_canal_grates import strips
from author_planet_terrain_flora import RESOURCES, emit, patch

RSI = "_RMC14/Structures/catwalk.rsi"
NAME = "CMU3DHybrisaLatticeCatwalk"
ART = bm.WORLD_SOURCE / "planet_hybrisa_lattice_art.yml"
WORLD = bm.WORLD_SOURCE / "garrison_environment.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetHybrisaLattice"


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert {"name":"latticefull"} in meta["states"]
    image = Image.open(folder / "latticefull.png").convert("RGBA")
    assert image.size == (32,32) and image.getchannel("A").histogram()[255] == 580
    mask = Image.new("RGBA",image.size,"white")
    mask.putalpha(image.getchannel("A"))
    taken = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    parts, art, lookup = [], [], {}
    for rect, _ in strips(mask):
        l,t,r,b = rect
        crop = image.crop(rect)
        key = crop.size,crop.tobytes()
        if key not in lookup:
            slot = 27253 + len(art)
            if slot in taken or slot >= 27380:
                raise ValueError(f"Unavailable lattice surface {slot}")
            sid = f"CMU3DPlanetHybrisaLatticeArt{slot}"
            path = FOLDER / (sid + ".png")
            lookup[key] = sid
            emit(path, bm.surfaces.png_bytes(crop),check)
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,
                            texture="/" + path.relative_to(RESOURCES).as_posix()))
        parts.append(patch(f"Steel {len(parts)+1}",(l/32-.5,.5-b/32,.028),
                           (r/32-.5,.5-t/32,.035),lookup[key],"XY","#FFFFFF"))
    model = dict(type="cmu3DModel", id=NAME, label="Hybrisa open lattice",status="draft",
                 sourcePrototypes=["RMCCatwalkHybrisaLattice"],referencePrototype="RMCCatwalkHybrisaLattice",
                 referenceRsi=RSI,referenceState="latticefull",sourceDirections=1,useEntityRotation=True,
                 description="Original open steel spans with a 0.035 tile support height.",parts=parts)
    raw = WORLD.read_text(encoding="utf8")
    entry = yaml.safe_dump([model],sort_keys=False)
    raw,count = re.subn(r"(?ms)^- type: cmu3DModel\n  id: "+NAME+r"\n(?:  [^\n]*\n)*",entry,raw)
    if count != 1:
        raise ValueError("Expected one canonical Hybrisa lattice")
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(WORLD,raw.encode(),check)
    emit(FOLDER/"LICENSE.txt",f"{RSI} / latticefull ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(bm.OUTPUT/(NAME+".glb"),bm.glb_bytes(bm.validate_model(model)),check)
    print(len(parts),"steel spans",len(art),"surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
