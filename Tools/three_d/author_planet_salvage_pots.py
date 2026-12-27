"""Rebuild the four N14 salvage pot poses from the ceramic profile and original sprigs."""
import argparse
import json
import math
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_floor_litter import RSI, SOURCE
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS=bm.WORLD_SOURCE/"planet_salvage_pots.yml"
ART=MODELS.with_name("planet_salvage_pots_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetSalvagePots"
PROTO="SalvageSpawnerPots"


def main(check):
    meta=json.loads((SOURCE/"meta.json").read_bytes())
    empty=np.array(Image.open(SOURCE/"pot_1.png").convert("RGBA"))
    occupied={int(slot) for path in bm.WORLD_SOURCE.rglob("*.yml") if path!=ART
              for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",path.read_bytes())}
    art=[]
    skins={}

    def skin(image):
        data=bm.surfaces.png_bytes(Image.fromarray(image))
        if data in skins:
            return skins[data]
        slot=33950+len(skins)
        assert slot not in occupied and slot<=36863
        sid=f"CMU3DPlanetPotSurface{slot}"
        path=TEXTURES/(sid+".png")
        emit(path,data,check)
        art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
        skins[data]=sid
        return sid

    models=[]
    for pose in range(1,5):
        state=f"pot_{pose}"
        assert {"name":state} in meta["states"]
        image=np.array(Image.open(SOURCE/(state+".png")).convert("RGBA"))
        parts=[]
        # Each vertical strip of clay follows a chord of the round vessel.
        # The rear rim and the recessed interior stay behind the near wall.
        for x in range(11,22):
            chord=math.sqrt(5.6**2-(x-16)**2)
            first,last=np.where(empty[:,x,3]>0)[0][[0,-1]]
            previous=None
            for y in range(first,last+2):
                section=None
                if y<=last:
                    interior=y<=32 and tuple(empty[y,x,:3])==(44,20,20)
                    lip=y<=30 and not interior and abs(x-16)<=3
                    inset=1.4 if y>=38 else .65 if y>=36 else 0
                    near,far=(chord-.8,chord) if lip else ((.3,chord) if interior else (-chord+inset,chord-inset))
                    section=(near,far)
                if section==previous:
                    continue
                if previous is not None:
                    near,far=previous
                    rgba=empty[start:y,x:x+1,:]
                    parts.append(patch("Curved ceramic wall",(x/32-.5,(near-11)/32,(41-y)/32),
                                       ((x+1)/32-.5,(far-11)/32,(41-start)/32),skin(rgba),"XZ","#FFFFFF"))
                start=y
                previous=section
        # Sprigs and soil differ from the empty pot. Cut their physical backing
        # to the occupied runs so spaces between twigs remain open.
        changed=(image[:,:,3]>0) & np.any(image!=empty,axis=2)
        if changed.any():
            rows,cols=np.where(changed)
            l,t,r,b=map(int,(min(cols),min(rows),max(cols)+1,max(rows)+1))
            foliage=image.copy()
            foliage[~changed]=0
            front=-17/32
            for x in range(l,r):
                runs=np.flatnonzero(np.diff(np.r_[False,changed[:,x],False])).reshape(-1,2)
                for top,bottom in runs:
                    side="#"+bytes(image[top,x,:3]).hex().upper()
                    parts.append(dict(label="Dry sprig and soil",min=vec((x/32-.5,front+.001,(41-bottom)/32)),
                                      max=vec(((x+1)/32-.5,front+.025,(41-top)/32)),color=side))
                # Connect the soil below each stem to the recessed opening.
                for y in range(30,33):
                    if changed[y,x] and tuple(empty[y,x,:3])==(44,20,20):
                        parts.append(dict(label="Soil inside the pot",min=vec((x/32-.5,front+.02,(40-y)/32)),
                                          max=vec(((x+1)/32-.5,-10/32,(41-y)/32)),
                                          color="#"+bytes(image[y,x,:3]).hex().upper()))
            parts.append(patch("Original dry sprig",(l/32-.5,front,(41-b)/32),(r/32-.5,front+.001,(41-t)/32),
                               skin(foliage[t:b,l:r]),"XZ","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id=f"CMU3DPlanetSalvagePot{pose}",label=f"Salvage clay pot {pose}",
                           status="draft",referencePrototype=PROTO,referenceRsi=RSI,referenceState=state,
                           randomSpritePrototypes=[PROTO],randomSpriteLayer="body",parts=parts))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),"pot poses;",len(art),"unique source strips")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
