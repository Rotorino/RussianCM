"""Build the intact, dented and fallen N14 litter bins from their actual source poses."""
import argparse
import json
import math
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_floor_litter import RSI, SOURCE
from author_planet_terrain_flora import RESOURCES, emit, patch

MODELS=bm.WORLD_SOURCE/"planet_salvage_bins.yml"
ART=MODELS.with_name("planet_salvage_bins_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetSalvageBins"
PROTO="SalvageSpawnerTrashbin"


def main(check):
    meta=json.loads((SOURCE/"meta.json").read_bytes())
    used={int(s) for path in bm.WORLD_SOURCE.rglob("*.yml") if path!=ART
          for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",path.read_bytes())}
    models,art,skins=[],[],{}
    for i,state in enumerate(("trashbin","trashbin-1","trashbin-2","trashbin-3")):
        assert {"name":state} in meta["states"]
        rgba=np.array(Image.open(SOURCE/(state+".png")).convert("RGBA"))
        fallen=i==3
        bottom=int(np.where(rgba[:,:,3]>0)[0].max()+1)
        parts=[]
        # Upright bins have vertical corrugations. On the fallen bin their
        # axis runs along X. Preserve the dented middle separately from the cap.
        field=rgba if fallen else rgba.transpose(1,0,2)
        for strip,row in enumerate(field):
            section=None
            for j in range(len(row)+1):
                shape=None
                if j<len(row) and row[j,3]:
                    x,y=(j,strip) if fallen else (strip,j)
                    lo,hi=np.flatnonzero(rgba[:,x,3] if fallen else rgba[y,:,3])[[0,-1]]
                    radial=strip-(lo+hi)/2
                    radius=(hi-lo+1)/2
                    chord=math.sqrt(max(.25,radius**2-radial**2))
                    mouth=(11<=x<=20 if fallen else 29<=y<=36) and tuple(row[j,:3])==(29,30,30)
                    near=1. if mouth else -chord
                    far=max(near+.25,chord)
                    shape=(near,far)
                if shape==section:
                    continue
                if section is not None:
                    near,far=section
                    l,t,r,b=(start,strip,j,strip+1) if fallen else (strip,start,strip+1,j)
                    data=bm.surfaces.png_bytes(Image.fromarray(rgba[t:b,l:r]))
                    if data not in skins:
                        slot=34000+len(skins)
                        assert slot not in used and slot<=36863
                        sid=f"CMU3DPlanetSalvageBinSurface{slot}"
                        path=TEXTURES/(sid+".png")
                        emit(path,data,check)
                        art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
                        skins[data]=sid
                    parts.append(patch("Recessed bin opening" if near==1. else "Rolled steel shell",
                                       (l/32-.5,(near-16)/32,(bottom-b)/32),
                                       (r/32-.5,(far-16)/32,(bottom-t)/32),skins[data],"XZ","#FFFFFF"))
                start=j
                section=shape
        models.append(dict(type="cmu3DModel",id=f"CMU3DPlanetSalvageBin{i+1}",status="draft",label=f"Salvage litter bin {i+1}",
                           referencePrototype=PROTO,referenceRsi=RSI,referenceState=state,
                           randomSpritePrototypes=[PROTO],randomSpriteLayer="body",parts=parts))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),"bin poses;",len(art),"unique source strips")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
