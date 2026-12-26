"""Build the Port Nereid offset sculpture from the corporate wings and stonework in its RSI."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
import inventory
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS = bm.WORLD_SOURCE / "planet_concrete_sculpture.yml"
ART = MODELS.with_name("planet_concrete_sculpture_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetConcreteSculpture"
PROTO = "RMCConcreteStatueOffset"
MODEL = "CMU3DPlanetConcreteStatueOffset"


def main(check):
    file = bm.ROOT / "Resources/Prototypes/_RMC14/Entities/Structures/Furniture/hybrisa_concrete_structure.yml"
    definitions = {d["id"]:d for d in inventory.load_yaml(file.read_bytes())}
    sprite = inventory.component_map(definitions["RMCConcreteStatue"])["Sprite"] | inventory.component_map(definitions[PROTO])["Sprite"]
    rsi = bm.resource_file(sprite["sprite"])
    state = sprite["state"]
    pixels = np.asarray(Image.open(rsi/(state+".png")).convert("RGBA"))
    assert pixels.shape==(64,64,4) and sprite["noRot"]
    ink = pixels[:,:,3] != 0
    rows,cols = np.indices(ink.shape)
    baseline = int(rows[ink].max()+1)
    parts,art = [],[]
    occupied = {int(slot) for path in bm.WORLD_SOURCE.glob("*.yml") if path!=ART
                for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",path.read_bytes())}

    def skin(label, rect, low, high, axis, mask):
        l,t,r,b = rect
        rgba = np.where(mask[t:b,l:r,None], pixels[t:b,l:r], 0)
        if not rgba[:,:,3].any():
            return
        slot = 35600+len(art)
        assert slot not in occupied and slot<=36863
        uid = f"CMU3DPlanetConcreteSculptureSurface{slot}"
        path = TEXTURES/(uid+".png")
        emit(path,bm.surfaces.png_bytes(Image.fromarray(rgba)),check)
        art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
        parts.append(patch(label,low,high,uid,axis,"#FFFFFF"))

    # The end of each painted top face gives the front edge of its stone block.
    # Use vertical strips on the two diagonals to carry that edge down the slope.
    regions = [
        ("Relief pedestal",rows>=38,0,41),
        ("Forward inclined block",(cols>=24)&(cols<44)&(rows>=np.maximum(24,56-cols))&(rows<37),5,27),
        ("Left upright",(cols>=13)&(cols<23)&(rows<32),10,20),
        ("Tall inclined block",(cols>=23)&(cols<52)&(rows<36),12,15),
        ("Stone base",np.ones_like(ink),6,32),
    ]
    remaining = ink.copy()
    for name,region,front,edge in regions:
        mask = remaining & region
        remaining &= ~region
        for left in range(0,64,6):
            strip = mask[:,left:left+6]
            ys,xs = np.where(strip)
            if not len(xs):
                continue
            l,r,t,b = int(left+xs.min()),int(left+xs.max()+1),int(ys.min()),int(ys.max()+1)
            seam = min(b-1,max(t,edge))
            x0,x1 = (l-32)/32,(r-32)/32
            z0,z1 = (baseline-b-front)/32,(baseline-seam-front)/32
            y = front/32
            skin(name+" front",(l,seam,r,b),(x0,y,z0),(x1,y+.001,z1),"XZ",mask)
            if seam>t:
                skin(name+" top",(l,t,r,seam),(x0,y,z1-.001),(x1,y+(seam-t)/32,z1),"XY",mask)
            # Every projected point of the return must lie inside the source stone.
            full = np.where(mask[:,l:r].all(axis=1))[0]
            for span in np.split(full,np.where(np.diff(full)!=1)[0]+1):
                if len(span)<3:
                    continue
                bottom = int(span[-1]+1)
                depth = min(16,(bottom-int(span[0]))//2)
                top = max(seam,int(span[0])+depth)
                if top>=bottom:
                    continue
                parts.append(dict(label=name+" stone return",
                                  min=vec((x0,y+.001,(baseline-bottom-front)/32)),
                                  max=vec((x1,y+depth/32,(baseline-top-front)/32-.001)),
                                  color="#"+bytes(pixels[bottom-1,l,:3]).hex().upper()))
    assert not remaining.any() and len(parts)<=128
    ox,oy = map(float,sprite["offset"].split(","))
    model = dict(type="cmu3DModel",id=MODEL,label="Offset Weyland-Yutani concrete sculpture",status="draft",
                 sourcePrototypes=[PROTO],referencePrototype=PROTO,referenceRsi=sprite["sprite"],referenceState=state,
                 sourceDirections=1,sourceSpriteOffset=sprite["offset"],groundOffset=vec((ox,oy+(32-baseline)/32)),
                 parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
    emit(MODELS,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    meta = json.loads((rsi/"meta.json").read_bytes())
    emit(TEXTURES/"LICENSE.txt",f"{sprite['sprite']} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    built, = bm.load_models(MODELS)
    emit(bm.OUTPUT/(MODEL+".glb"),bm.glb_bytes(built),check)
    print(f"{len(parts)} parts, {len(art)} atlas entries, {ink.sum()} painted source pixels")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
