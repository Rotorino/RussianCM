"""Source-facing tinted floor rugs and the Bosenmori saved Bengal layer."""
import argparse
import json
import re
import numpy as np
from PIL import Image, ImageColor
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODELS = bm.WORLD_SOURCE / "planet_floor_rugs.yml"
ART = bm.WORLD_SOURCE / "planet_floor_rugs_art.yml"
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetFloorRugs"
RUG = "_RMC14/Structures/Furniture/Carpets/rug.rsi"
HIDE = "CMU14/HunterShip/obj/structures/props/ice_colony/Tiger_Rugs.rsi"
TINTS = {"Grey":"#3D3D3D", "Blue":"#3C588C", "Red":"#8C3C3C"}


def generate(check):
    taken = {int(s) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for s in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    models, art, textures, credits = [], [], {}, {}
    for variant in [*TINTS, "GreyUpper", "Bengal"]:
        hide = variant == "Bengal"
        shade = "Red" if hide else variant.removesuffix("Upper")
        tint = TINTS[shade]
        ref = "RMCColourableRug" + shade
        rsi, state = (HIDE, "Bengal") if hide else (RUG, "colorable_rug")
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / "meta.json").read_bytes())
        assert meta["size"] == {"x":64, "y":64} and {"name":state, "directions":4} in meta["states"]
        credits[rsi] = f"{rsi} ({meta['license']})\n{meta['copyright']}\n"
        sheet = Image.open(folder / (state+".png")).convert("RGBA")
        assert sheet.size == (128,128)
        ids = ["CMU3DPlanetFloorRug" + variant + face for face in ("South","North","East","West")]
        for d, name in enumerate(ids):
            x, y = d%2*64, d//2*64
            pixels = np.asarray(sheet.crop((x,y,x+64,y+64)), dtype=np.int32)
            frame = Image.fromarray(((pixels * ImageColor.getcolor(tint,"RGBA") + 127)//255).astype(np.uint8))
            parts = []
            # Stock draws the grid before FloorTiles sprites. The grid composite ends at .006.
            z = .020 if variant == "GreyUpper" else .018
            for top in (0,32):
                for left in (0,32):
                    tile = frame.crop((left,top,left+32,top+32))
                    if not (rect := tile.getbbox()):
                        continue
                    l,t,r,b = rect
                    crop = tile.crop(rect)
                    key = crop.size,crop.tobytes()
                    if key not in textures:
                        slot = 26789 + len(art)
                        if slot > 26839 or slot in taken:
                            raise ValueError(f"Unavailable rug surface {slot}")
                        sid = f"CMU3DPlanetFloorRugSurface{slot}"
                        file = TEXTURES / (sid+".png")
                        textures[key] = sid
                        emit(file,bm.surfaces.png_bytes(crop),check)
                        art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,
                                        texture="/"+file.relative_to(RESOURCES).as_posix()))
                    parts.append(patch("Hide" if hide else f"Weave {len(parts)+1}",
                                       ((left+l)/32-1,1-(top+b)/32,z-.001),
                                       ((left+r)/32-1,1-(top+t)/32,z),textures[key],"XY","#FFFFFF"))
            model = dict(type="cmu3DModel",id=name,label=variant+" floor rug",status="draft",
                         sourcePrototypes=[ref] if d==0 and variant in TINTS else [],
                         referencePrototype=ref,referenceRsi=rsi,referenceState=state,referenceTint=tint,
                         bakedSpriteTint=tint,sourceDirections=4,referenceDirection=d,
                         directionalModels=ids.copy(),sourceCardinalFacings=[0]*4,parts=parts)
            if hide:
                model.update(groundOffset="0.5,0.5")
            else:
                # Each woven strip is opaque over the entire rectangle. The saved hide is not.
                model["supportSurfaces"] = [part["label"] for part in parts]
            models.append(model)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt","\n".join(credits.values()).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),"rug poses",len(art),"surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
