"""Reconstruct the inscribed Port Nereid obelisk and its pointed basalt crown."""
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

MODELS = bm.WORLD_SOURCE/"planet_basalt_obelisk.yml"
ART = MODELS.with_name("planet_basalt_obelisk_art.yml")
PROTO = "RMCAncientObelisk"
MODEL = "CMU3DPlanetBasaltObelisk"


def main(check):
    path = bm.ROOT/"Resources/Prototypes/_RMC14/Entities/Structures/Misc/port_nereid.yml"
    definition, = [row for row in inventory.load_yaml(path.read_bytes()) if row["id"]==PROTO]
    sprite = inventory.component_map(definition)["Sprite"]
    folder = bm.resource_file(sprite["sprite"])
    state = sprite["state"]
    image = Image.open(folder/(state+".png")).convert("RGBA")
    alpha = np.asarray(image)[:,:,3]
    assert image.size==(32,128) and alpha[-1].any()
    occupied = {int(s) for file in bm.WORLD_SOURCE.glob("*.yml") if file!=ART
                for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",file.read_bytes())}
    parts,art,skins = [],[],{}
    textures = RESOURCES/"Textures/CMU14/ThreeD/PlanetBasaltObelisk"

    def surface(label,rect,low,high,axis):
        content = bm.surfaces.png_bytes(image.crop(rect))
        if content not in skins:
            slot = 35700+len(art)
            assert slot not in occupied and slot<=36863
            uid = f"CMU3DPlanetObeliskSurface{slot}"
            file = textures/(uid+".png")
            emit(file,content,check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            skins[content] = uid
        parts.append(patch(label,low,high,skins[content],axis,"#FFFFFF"))

    # Continuous stone shaft with a recessed rear face. The carved front is a
    # single copy of the stock inscription, including the dark beveled borders.
    l,r = np.where(alpha[-1])[0][[0,-1]]
    l,r = int(l),int(r+1)
    x0,x1 = (l-16)/32,(r-16)/32
    shoulder = 11
    surface("Inscribed basalt shaft",(l,shoulder,r,128),(x0,0,0),(x1,.001,(128-shoulder)/32),"XZ")
    parts.append(dict(label="Solid basalt shaft",min=vec((x0,.001,0)),max=vec((x1,18/32,(128-shoulder-18)/32)),color="#1A1A1A"))
    for x in range(l,r):
        top = int(np.flatnonzero(alpha[:,x])[0])
        seam = top+max(1,(shoulder-top)//2)
        depth = (seam-top)/32
        z = (128-seam)/32
        a,b = (x-16)/32,(x+1-16)/32
        surface("Crown front",(x,seam,x+1,shoulder),(a,0,(128-shoulder)/32),(b,.001,z),"XZ")
        surface("Crown upper facet",(x,top,x+1,seam),(a,0,z-.001),(b,depth,z),"XY")
        parts.append(dict(label="Solid basalt crown",min=vec((a,.001,(128-shoulder-18)/32)),
                          max=vec((b,depth,z-.001)),color="#1A1A1A"))
        # Continue the sloping rear of the crown to the back of the shaft.
        for step in range(1,4):
            back = depth+(18/32-depth)*step/3
            front = depth+(18/32-depth)*(step-1)/3
            parts.append(dict(label="Rear basalt facet",min=vec((a,front,(128-shoulder-18)/32)),
                              max=vec((b,back,z+depth-back-.001)),color="#141414"))
    assert len(parts)<=128
    model = dict(type="cmu3DModel",id=MODEL,label="Inscribed basalt obelisk",status="draft",sourcePrototypes=[PROTO],
                 referencePrototype=PROTO,referenceRsi=sprite["sprite"],referenceState=state,sourceDirections=1,
                 sourceSpriteOffset="0,0",sourceSpriteRotates=True,useEntityRotation=True,groundOffset="0,-2",
                 rotateGroundOffset=True,parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
    emit(MODELS,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    meta = json.loads((folder/"meta.json").read_bytes())
    emit(textures/"LICENSE.txt",f"{sprite['sprite']} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    built, = bm.load_models(MODELS)
    emit(bm.OUTPUT/(MODEL+".glb"),bm.glb_bytes(built),check)
    print(f"{len(parts)} parts, {len(art)} atlas entries, {np.count_nonzero(alpha)} painted source pixels")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
