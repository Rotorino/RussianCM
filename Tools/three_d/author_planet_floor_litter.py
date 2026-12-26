"""Source-cut crushed cans, bottles and cartons in the N14 floor debris family."""
import argparse
import json
import re
from collections import Counter

import numpy as np
from PIL import Image
import yaml

import build_models as bm
import inventory
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS=bm.WORLD_SOURCE/"planet_floor_litter.yml"
ART=MODELS.with_name("planet_floor_litter_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetFloorLitter"
RSI="CMU14/N14content/world.rsi"
SOURCE=RESOURCES/"Textures"/RSI


def main(check):
    others=[p.read_bytes() for p in bm.WORLD_SOURCE.glob("*.yml") if p not in (ART,MODELS)]
    slots={int(n) for raw in others for n in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    counts=Counter()
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        for group in re.finditer(rb"(?ms)^- proto: DecorFloorFood([2-6])\r?\n(.*?)(?=^- proto:|\Z)",path.read_bytes()):
            counts[int(group[1])]+=group[2].count(b"  - uid: ")
            assert b"    - type: Sprite" not in group[2],path
    meta=json.loads((SOURCE/"meta.json").read_bytes())
    states={r["name"]:r for r in meta["states"]}
    prototypes=RESOURCES/"Prototypes/CMU14/Entities/Structures/Misc/n14decorports.yml"
    source_states={r["id"]:next((c.get("state") for c in r.get("components",[]) if c["type"]=="Sprite"),None)
                   for r in inventory.load_yaml(prototypes.read_bytes()) if r.get("id","").startswith("DecorFloorFood")}
    models,art=[],[]
    for n in sorted(counts):
        proto=f"DecorFloorFood{n}"
        assert not any(re.search(rb"(?m)^  - "+proto.encode()+rb"\r?$",raw) for raw in others),proto
        state=source_states[proto]
        assert states[state].get("directions",1)==1 and "delays" not in states[state]
        img=np.array(Image.open(SOURCE/(state+".png")).convert("RGBA"))
        assert img.shape==(48,32,4) and set(np.unique(img[:,:,3]))=={0,255}
        # The top sixteen rows of every source pose are empty. Preserve the
        # original 32x48 pivot while working on the occupied lower 32 rows.
        assert not img[:16,:,3].any()
        img=img[16:,:,:]
        painted=img[:,:,3]>0
        inset=painted.copy()
        heights=np.zeros_like(painted,dtype=int)
        for level in range(1,5):
            heights[inset]=level
            padded=np.pad(inset,1)
            inset=inset & padded[:-2,1:-1] & padded[2:,1:-1] & padded[1:-1,:-2] & padded[1:-1,2:]
        parts=[]
        for level in range(1,int(heights.max())+1):
            visible=heights==level
            low=.003 if level==1 else .003+.020*(level-1)
            high=.003+.020*level
            colors=sorted(map(tuple,img[visible,:3]),key=lambda c:sum(map(int,c)))
            side="#"+bytes(colors[len(colors)//4]).hex().upper()
            for index,(rect,_) in enumerate(rectangles((heights>=level).astype(int))):
                l,t,r,b=rect
                parts.append(dict(label=f"crushed container profile {level}.{index+1}",
                    min=vec((l/32-.5,(8-b)/32,low)),max=vec((r/32-.5,(8-t)/32,high-.001)),color=side))
            ys,xs=np.where(visible)
            l,t,r,b=map(int,(xs.min(),ys.min(),xs.max()+1,ys.max()+1))
            skin=img.copy()
            skin[~visible]=0
            slot=33850+len(art)
            assert slot not in slots and slot<=36863
            surface=f"CMU3DPlanetLitterSurface{slot}"
            path=TEXTURES/(surface+".png")
            emit(path,bm.surfaces.png_bytes(Image.fromarray(skin[t:b,l:r])),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            parts.append(patch("source container skin "+str(level),(l/32-.5,(8-b)/32,high-.001),
                               (r/32-.5,(8-t)/32,high),surface,"XY","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label="Discarded containers "+str(n),
            status="draft",sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,referenceState=state,
            useEntityRotation=False,parts=parts))
    assert sum(counts.values())==22
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in bm.load_models(MODELS):
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(m),check)
    print(dict(counts),len(art),"surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
