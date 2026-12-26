"""Directional basalt, metal and stair edges on Charon's Crucible."""
import argparse
import json
import re
import numpy as np
import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch
from author_planet_kutjevo_edge import regions

WORLD = bm.WORLD_SOURCE / "planet_charon_platforms.yml"
ART = bm.WORLD_SOURCE / "planet_charon_platforms_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonPlatforms"
RSI = "CMU14/Structures/CharonsCrucible/platforms.rsi"
STATES = {
    "CMUPlatformLavaRock": "lava_platform",
    "CMUPlatformCornerLavaRock": "lava_platform_deco",
    "CMUPlatformLavaMetal": "lava_metalplatform",
    "CMUPlatformCornerLavaMetal": "lava_metalplatform_deco",
    "CMUPlatformLavaMetalStairLeft": "lava_metalplatform_stair",
    "CMUPlatformLavaMetalStairRight": "lava_metalplatform_stair_alt",
}


def frames(source, state):
    sheet = Image.open(source/(state+".png")).convert("RGBA")
    assert sheet.size == (64,64)
    return [sheet.crop((x,y,x+32,y+32)) for y in (0,32) for x in (0,32)]


def profile(proto, direction, frame):
    """Partition by source alpha. North faces expose the riser below the edge."""
    rgba = np.asarray(frame)
    alpha = rgba[:,:,3]
    assert set(np.unique(alpha)) <= {0,65,113,255}
    height = np.where(alpha==255, .19, 0.)
    if direction==1 and "Corner" not in proto:
        y = np.arange(32)[:,None]
        level = np.clip((y-5)//3,0,4)
        if "Stair" in proto:
            level = np.clip(y//4,0,4)
        height = np.where(height>0,.19-.035*level,0)
    return np.where((alpha>0)&(alpha<255),.014,height)


def generate(check):
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    assert meta["size"] == dict(x=32,y=32)
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    models,art,crops = [],[],{}
    def surface(image):
        key = image.size,image.tobytes()
        if key not in crops:
            slot = 26400+len(art)
            if slot >= 28000 or slot in occupied:
                raise ValueError(f"Unavailable lava platform surface {slot}")
            name = f"CMU3DPlanetCharonPlatformSurface{slot}"
            file = FOLDER/(name+".png")
            emit(file,bm.surfaces.png_bytes(image),check)
            crops[key] = name
            art.append(dict(type="cmu3DSurface",id=name,atlasIndex=slot,
                            texture="/"+file.relative_to(RESOURCES).as_posix()))
        return crops[key]

    sheets = {proto:frames(source,state) for proto,state in STATES.items()}
    heights = {proto:[profile(proto,i,frame) for i,frame in enumerate(poses)] for proto,poses in sheets.items()}
    for proto,state in STATES.items():
        assert {"name":state,"directions":4} in meta["states"]
        ids = ["CMU3DPlanet"+proto[3:]+suffix for suffix in ("","North","East","West")]
        # Straight edges and their corner pieces use common disjoint footprints.
        family = [k for k in STATES if ("Rock" in k)==("Rock" in proto) and "Stair" not in k]
        for direction,uid in enumerate(ids):
            frame = sheets[proto][direction]
            grid = heights[proto][direction]
            partition = [grid] if "Stair" in proto else [h for k in family for h in heights[k]]
            parts = []
            for x,y,right,bottom in regions(np.stack(partition)):
                z = float(grid[y,x])
                if not z:
                    continue
                image = frame.crop((x,y,right,bottom))
                alpha = image.getchannel("A").getextrema()
                assert alpha[0] == alpha[1] and alpha[0]>0
                shadow = alpha[0]<255
                image.putalpha(255)
                part = patch(f"Lava edge {x}.{y}.{right}.{bottom}",
                             (x/32-.5,.5-bottom/32,.012 if shadow else 0),
                             (right/32-.5,.5-y/32,z),surface(image),"XY",
                             f"#FFFFFF{alpha[0]:02X}" if shadow else "#FFFFFF")
                if shadow:
                    part["singleSided"] = True
                parts.append(part)
            models.append(dict(type="cmu3DModel",id=uid,status="draft",label=f"Charon {state} {direction}",
                               sourcePrototypes=[] if direction else [proto],referencePrototype=proto,
                               referenceRsi=RSI,referenceState=state,referenceDirection=direction,
                               sourceDirections=4,directionalModels=ids.copy(),useEntityRotation=True,
                               yawOffset=(0,-180,-90,90)[direction],
                               description="Source-facing lava border. Riser depth and tread heights are inferred.",
                               parts=parts))
    for file,data in ((WORLD,models),(ART,art)):
        emit(file,yaml.safe_dump(data,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt",(f"{RSI} ({meta['license']})\n{meta['copyright']}\n"
         "Platform panels use original directional frames. Shadow opacity is carried by the model material. "
         "The derivatives retain the source license.\n").encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in models:
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(bm.validate_model(m)),check)
    print(len(models),len(art),[len(m["parts"]) for m in models])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
