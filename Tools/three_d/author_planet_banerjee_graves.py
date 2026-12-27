"""Build the two Banerjee grave marker variants from the original CM13 states."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS=bm.WORLD_SOURCE/"planet_banerjee_graves.yml"
ART=MODELS.with_name("planet_banerjee_graves_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetBanerjeeGraves"
BINDINGS = {"RMCGravestone2": ("gravestone","gravestone2"), "RMCGravestone3": ("gravestone","gravestone3")}


def sections(state,pixels):
    y,x=np.indices((32,32))
    painted=pixels[:,:,3]>0
    aged=state=="gravestone3"
    # The cleaner drawing starts one row lower and leaves two empty rows below the stone.
    row=y if aged else y-1
    vessel=painted & (x<=6) & (y<=26)
    stone=painted & ~vessel
    tablet=stone & (x>=12) & (x<20) & (row<24)
    plaque=stone & (x>=10) & (x<22) & (row>=27) if aged else np.zeros_like(stone)
    sprigs=stone & ~tablet & ~plaque & ((x<8)|(x>=24)|(row<16))
    shoulder=stone & ~(tablet|plaque|sprigs) & (row<24)
    base=stone & ~(tablet|plaque|sprigs|shoulder)
    result=[("Tablet",tablet,.115,.315),("Shoulders",shoulder,.075,.345),
            ("Footing",base,.04,.38)]
    if aged:
        result.extend([("Front plaque",plaque,.0,.18),("Sprigs",sprigs,.02,.13),
                       ("Side offering",vessel,.18,.33)])
    assert np.array_equal(sum(m.astype(int) for _,m,*_ in result),painted)
    return result


def main(check):
    others=[p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (MODELS,ART)]
    used={int(s) for raw in others for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    models,art,licenses=[],[],[]
    for proto,(folder,state) in BINDINGS.items():
        assert not any(re.search(rb"(?m)^  - "+proto.encode()+rb"\r?$",raw) for raw in others)
        rsi=f"_RMC14/Structures/Furniture/{folder}.rsi"
        source=bm.resource_file(rsi)
        meta=json.loads((source/"meta.json").read_bytes())
        assert {"name":state} in meta["states"]
        pixels=np.array(Image.open(source/(state+".png")).convert("RGBA"))
        layers=sections(state,pixels)
        parts=[]
        for label,mask,near,far in layers:
            # Preserve the horizontal spacing. Each free-standing object rests on the floor.
            floor=27 if label=="Side offering" else (30 if state=="gravestone2" else 32)
            body=mask.copy()
            if label=="Footing" and state=="gravestone3":
                body[27:32,10:22]=True
            yy,xx=np.where(mask)
            l,t,r,b=map(int,(xx.min(),yy.min(),xx.max()+1,yy.max()+1))
            skin=pixels.copy()
            skin[~mask]=0
            slot=26780+len(art)
            assert slot not in used and slot <= 26788
            sid=f"CMU3DPlanetBanerjeeMarkerSurface{slot}"
            path=TEXTURES/(sid+".png")
            emit(path,bm.surfaces.png_bytes(Image.fromarray(skin[t:b,l:r])),check)
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            colors=sorted(map(tuple,pixels[mask,:3]),key=lambda c:sum(map(int,c)))
            tint="#"+bytes(colors[len(colors)//2]).hex().upper()
            for (x0,y0,x1,y1),_ in rectangles(body.astype(int)):
                parts.append(dict(label=label,min=vec((x0/32-.5,near-.5+.001,(floor-y1)/32)),
                                  max=vec((x1/32-.5,far-.5,(floor-y0)/32)),color=tint))
            parts.append(patch(label+" source face",(l/32-.5,near-.5,(floor-b)/32),
                               (r/32-.5,near-.5+.001,(floor-t)/32),sid,"XZ","#FFFFFF"))
        model=dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label="Stone grave marker" if state=="gravestone2" else "Overgrown grave marker with offering",
                   status="draft",referencePrototype=proto,sourcePrototypes=[proto],referenceRsi=rsi,referenceState=state,
                   sourceDirections=1,useEntityRotation=True,parts=parts)
        models.append(model)
        licenses.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt","\n".join(licenses).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),"grave markers;",len(art),"source skins")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
