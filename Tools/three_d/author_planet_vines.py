"""Derive two depth bands per vine state from the original RSI and retain open ground."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

SOURCE = bm.WORLD_SOURCE / "garrison_environment.yml"
EXTRA = bm.WORLD_SOURCE / "planet_vines.yml"
ART = bm.WORLD_SOURCE / "planet_vine_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetVines"
RSI = "_RMC14/Objects/vines.rsi"


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert meta["size"] == {"x":32, "y":32}
    source = SOURCE.read_text(encoding="utf-8")
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    art, extra, models = [], [], []
    for family, count in (("Light",3),("Heavy",6)):
        prototype = "CMVines"+family
        base = "CMU3D"+family+"Vines"
        for index in range(1,count+1):
            state = f"{family.lower()}_{index}"
            assert {"name":state} in meta["states"]
            frame = Image.open(folder/(state+".png")).convert("RGBA")
            assert frame.size == (32,32) and set(frame.getchannel("A").tobytes()) == {0,255}
            colors = [sum(frame.getpixel((x,y))[:3]) for x in range(32) for y in range(32) if frame.getpixel((x,y))[3]]
            cutoff = sorted(colors)[len(colors)*2//3]
            leaves = frame.copy()
            for y in range(32):
                for x in range(32):
                    if sum(frame.getpixel((x,y))[:3]) < cutoff:
                        leaves.putpixel((x,y),(0,0,0,0))
            assert leaves.getbbox() and Image.alpha_composite(frame,leaves).tobytes() == frame.tobytes()
            parts = []
            ridge, height = (.045,.095) if family=="Light" else (.093,.185)
            for label,image,bottom,top in (("Twisted stems",frame,.012,ridge),("Raised leaves",leaves,ridge,height)):
                slot = 36681+len(art)
                if slot in occupied or slot>36698:
                    raise ValueError(f"Unavailable vine surface {slot}")
                surface = f"CMU3DPlanetVinesSurface{slot}"
                path = FOLDER/(surface+".png")
                emit(path,bm.surfaces.png_bytes(image),check)
                art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                                texture="/"+path.relative_to(RESOURCES).as_posix()))
                parts.append(patch(label,(-.5,-.5,bottom),(.5,.5,top),surface,"XY","#FFFFFF"))
            uid = base if index==1 else f"CMU3DPlanet{family}Vines{index}"
            model = dict(type="cmu3DModel",id=uid,label=f"{family} vines {index}",status="draft",
                         sourcePrototypes=[],referencePrototype=prototype,referenceRsi=RSI,referenceState=state,
                         randomSpritePrototypes=[prototype],randomSpriteLayer="0",sourceDirections=1,
                         description="Layer zero selects the original vine mat. Stem and leaf heights are inferred.",parts=parts)
            if index==1:
                start = source.index("- type: cmu3DModel\n  id: "+base+"\n")
                end = source.index("\n- type:",start)
                source = source[:start]+yaml.safe_dump([model],sort_keys=False).rstrip()+source[end:]
            else:
                extra.append(model)
            models.append(model)
    emit(SOURCE,source.encode(),check)
    emit(EXTRA,yaml.safe_dump(extra,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(bm.validate_model(model)),check)
    return models


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
