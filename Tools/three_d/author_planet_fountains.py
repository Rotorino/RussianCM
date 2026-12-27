"""Carve the Hunter fountain heads and separate the painted stream from the cast shadow."""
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

MODELS = bm.WORLD_SOURCE/"planet_fountain_heads.yml"
ART = MODELS.with_name("planet_fountain_heads_art.yml")
TEXTURES = RESOURCES/"Textures/CMU14/ThreeD/PlanetFountains"
PREFIX = "CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsFountainHead"
RSI = "CMU14/Yautja/Structures/32x32_hunter_props.rsi"


def main(check):
    definitions = inventory.load_yaml((RESOURCES/"Prototypes/CMU14/Maps/Ships/HunterShip/huntership_visuals.yml").read_bytes())
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    states = {s["name"]:s for s in meta["states"]}
    dry = np.array(Image.open(folder/"fountain_head_static.png").convert("RGBA"))
    art,skins,models = [],{},[]
    used = {int(slot) for p in bm.WORLD_SOURCE.glob("*.yml") if p!=ART
            for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",p.read_bytes())}

    def texture(image):
        data = bm.surfaces.png_bytes(Image.fromarray(image))
        if data not in skins:
            slot = 35800+len(art)
            assert slot not in used and slot<=36863
            uid = f"CMU3DPlanetFountainSurface{slot}"
            file = TEXTURES/(uid+".png")
            emit(file,data,check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            skins[data] = uid
        return skins[data]

    for proto in (d for d in definitions if d["id"].startswith(PREFIX)):
        sprite = inventory.component_map(proto)["Sprite"]
        state = sprite["layers"][0]["state"]
        assert sprite["sprite"]==RSI and sprite["noRot"] and sprite["overrideDir"]=="South" and sprite["enableOverrideDir"]
        flowing = state=="fountain_head_flowing"
        support = .018 if flowing else .055
        offset = tuple(map(float,sprite["offset"].split(",")))
        delays = states[state].get("delays",[[1.]])[0]
        sheet = np.array(Image.open(folder/(state+".png")).convert("RGBA"))
        frames = []
        for i in range(len(delays)):
            top,left = i//(sheet.shape[1]//32)*32,i%(sheet.shape[1]//32)*32
            frame = sheet[top:top+32,left:left+32]
            stone = (dry[:,:,3]==255)&(frame==dry).all(axis=2)
            parts = []
            # Brow, snout, jaw and beveled cheeks stand forward of the skull.
            for l,r,seam in ((8,10,7),(10,12,17),(12,14,18),(14,18,19),(18,20,18),(20,22,17),(22,24,7)):
                # The dry heads stand against the south face of the hull. Their
                # shorter physical brow keeps the silhouette above that backing.
                if not flowing:
                    seam = min(seam,14)
                block = np.where(stone[:,l:r,None],dry[:,l:r],0)
                x0,x1 = (l-16)/32,(r-16)/32
                high = support+(32-seam)/32
                for label,t,b,low,end,axis in [
                    ("Stone brow",0,seam,(x0,0,high-.001),(x1,seam/32,high),"XY"),
                    ("Carved muzzle",seam,26,(x0,0,support+6/32),(x1,.001,high),"XZ")]:
                    if block[t:b,:,3].any():
                        parts.append(patch(label,low,end,texture(block[t:b]),axis,"#FFFFFF"))
                # Each return stays within the outline of its own strip. The back
                # of the upper skull can cantilever over the raised north rim.
                rows = np.where(stone[:,l:r].all(axis=1))[0]
                for span in np.split(rows,np.where(np.diff(rows)!=1)[0]+1):
                    if len(span)<4:
                        continue
                    a,b = int(span[0]),int(span[-1]+1)
                    depth = min(12,(b-a)//2)
                    zlo = support+(32-b)/32
                    zhi = support+(32-max(a+depth,seam))/32-.001
                    if zhi>zlo:
                        parts.append(dict(label="Stone return",min=vec((x0,.001,zlo)),max=vec((x1,depth/32,zhi)),
                                          color="#"+bytes(dry[b-1,l,:3]).hex().upper()))
            # Under the opaque jaws the stone rests on the floor of the basin.
            parts.append(dict(label="Stone bearing",min=vec((-.0625,.25,support)),max=vec((.0625,.375,support+.22)),color="#413A34"))
            if flowing:
                moving = (frame!=dry).any(axis=2)
                assert moving.sum()==43 and np.all(frame[moving,3]==255)
                water = np.where(moving[:,:,None],frame,0)[22:32,13:19]
                parts.append(patch("Flowing water",(-3/32,-.001,support+.001),(3/32,0,support+.001+10/32),
                                   texture(water),"XZ","#FFFFFF"))
            shadow = np.where((frame[:,:,3]==46)[:,:,None],frame,0)
            assert np.all(shadow[:,:,:3]==0)
            parts.append(patch("Fountain shadow",(-.5,0,support-.001),(.5,1,support),texture(shadow),"XY","#FFFFFF"))
            frames.append(dict(parts=parts))
        model = dict(type="cmu3DModel",id="CMU3DPlanetFountain"+proto["id"][len(PREFIX):],label=proto["name"],status="draft",
                     sourcePrototypes=[proto["id"]],referencePrototype=proto["id"],referenceRsi=RSI,referenceState=state,
                     sourceDirections=1,referenceDirection=0,sourcePinnedFacing=True,referenceTint="#FFFFFF",
                     sourceSpriteOffset=sprite["offset"],groundOffset=vec((offset[0],offset[1]-.5-support)),
                     parts=deepcopy(frames[0]["parts"]),spriteStates={state:dict(frames=frames,delays=delays)})
        models.append(model)
    assert len(models)==3
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(f"{len(models)} poses, {len(art)} source textures")


if __name__=="__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check",action="store_true")
    main(args.parse_args().check)
