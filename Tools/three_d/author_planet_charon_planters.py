"""Dark plated planters with a shared frame and replaceable soil or drainage bed."""
import argparse
import json
import re

from PIL import Image
import yaml
import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

WORLD = bm.WORLD_SOURCE / "planet_charon_planters.yml"
ART = bm.WORLD_SOURCE / "planet_charon_planters_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonPlanters"
RSI = "CMU14/Decals/CharonsCrucible/props.rsi"
PREFIX = "CMUPlanterBoxPlatedDark"


def generate(check):
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    assert meta["size"] == dict(x=32,y=32)
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    models, art, known = [], [], {}
    for filled,side in ((True,"east"),(False,"south")):
        state = "planter_box_lava_"+side
        proto = PREFIX + ("" if filled else "Empty")
        image = Image.open(source/(state+".png")).convert("RGBA")
        assert {"name":state} in meta["states"] and image.size == (32,32)
        assert image.getchannel("A").getextrema() == (255,255)
        parts = []

        def panel(label,x0,y0,x1,y1,height):
            crop = image.crop((x0,y0,x1,y1))
            # Preserve source cell boundaries even at grazing angles.
            assert all(32 % length == 0 for length in crop.size)
            payload = bm.surfaces.png_bytes(crop.resize((32,32),Image.Resampling.NEAREST))
            if payload not in known:
                slot = 26320+len(art)
                if slot in occupied or slot >= 26360:
                    raise ValueError(f"Unavailable plated planter surface {slot}")
                surface = f"CMU3DPlanetPlatedPlanterSurface{slot}"
                file = FOLDER/(surface+".png")
                emit(file,payload,check)
                art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                                texture="/"+file.relative_to(RESOURCES).as_posix()))
                known[payload] = surface
            parts.append(patch(label,(x0/32-.5,.5-y1/32,0),(x1/32-.5,.5-y0/32,height/32),
                               known[payload],"XY","#FFFFFF"))

        panel("Back rail",0,0,32,4,9)
        panel("Front rail",0,26,32,28,9)
        panel("Plated fascia",0,28,32,32,8)
        for row,(top,bottom) in enumerate(((4,20),(20,24),(24,26))):
            panel(f"West rail {row}",0,top,4,bottom,9)
            panel(f"East rail {row}",28,top,32,bottom,9)
            # The client raises a live plant child seven source pixels above the planter.
            material = "Soil" if filled else "Drainage"
            panel(f"{material} west {row}",4,top,20,bottom,7 if filled else 3)
            panel(f"{material} east {row}",20,top,28,bottom,7 if filled else 3)
        label = "filled" if filled else "empty"
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+proto[3:],status="draft",
                           label="Dark plated planter, "+label,sourcePrototypes=[proto],
                           referencePrototype=proto,referenceRsi=RSI,referenceState=state,sourceDirections=1,
                           description="Shared plated frame with an inset bed. Soil exchange replaces the entity. "
                                       "Plant children retain their live growth state.",parts=parts))
    for file,data in ((WORLD,models),(ART,art)):
        emit(file,yaml.safe_dump(data,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",(f"{RSI} ({meta['license']})\n{meta['copyright']}\n"
         "Plated planter panels use nearest-neighbor crops of planter_box_lava_east and planter_box_lava_south. "
         "Derivatives retain the source license.\n").encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in models:
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(bm.validate_model(m)),check)
    print(len(models),len(art),[len(m["parts"]) for m in models])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
