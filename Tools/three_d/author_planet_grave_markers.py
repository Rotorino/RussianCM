"""Form the Bosenmori grave stone and wooden crosses from their original CM13 art."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS=bm.WORLD_SOURCE/"planet_grave_markers.yml"
ART=MODELS.with_name("planet_grave_markers_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetGraveMarkers"
BINDINGS={"RMCGraveCross":("cross","cross1"),"RMCGravestone1":("gravestone","gravestone1")}


def sections(state,pixels):
    y,x=np.indices((32,32))
    painted=pixels[:,:,3]>0
    if state=="cross1":
        arm=painted & (y>=19) & (y<23)
        shaft=painted & ~arm
        hidden=(x>=14)&(x<17)&(y>=19)&(y<23)
        # Leave the carved face fixed. At Bosenmori's saved -0.125 Y offset,
        # the rear of the post clears the front leaves at -0.508 by 0.001.
        return [("Wooden post",shaft,shaft|hidden,.015,.116),("Crossbeam",arm,arm,-.02,.063)]
    leaves=painted & np.all(pixels[:,:,:3]==[81,88,54],axis=2) & ((x<6)|(x>25))
    stone=painted & ~leaves
    tablet=stone & (x>=10) & (x<=21) & (y<25)
    shoulder=stone & (x>=8) & (x<=23) & (y<27) & ~tablet
    upright=stone & (y<30) & ~tablet & ~shoulder
    plinth=stone & ~(tablet|shoulder|upright)
    # Neighboring courses meet along their shared edges and overlap in depth.
    return [("Inscribed tablet",tablet,tablet,.115,.315),
            ("Inner stone course",shoulder,shoulder,.075,.345),
            ("Outer stone course",upright,upright,.045,.365),
            ("Stone footing",plinth,plinth,0,.38),
            ("Leaves",leaves,leaves,-.008,.048)]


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
        assert np.array_equal(sum(mask.astype(int) for _,mask,_,_,_ in layers),pixels[:,:,3]>0)
        parts=[]
        for label,mask,body,near,far in layers:
            yy,xx=np.where(mask)
            l,t,r,b=map(int,(xx.min(),yy.min(),xx.max()+1,yy.max()+1))
            skin=pixels.copy()
            skin[~mask]=0
            slot=34370+len(art)
            assert slot not in used
            sid=f"CMU3DPlanetMarkerSurface{slot}"
            path=TEXTURES/(sid+".png")
            emit(path,bm.surfaces.png_bytes(Image.fromarray(skin[t:b,l:r])),check)
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            colors=sorted(map(tuple,pixels[mask,:3]),key=lambda c:sum(map(int,c)))
            tint="#"+bytes(colors[len(colors)//2]).hex().upper()
            for (x0,y0,x1,y1),_ in rectangles(body.astype(int)):
                parts.append(dict(label=label,min=vec((x0/32-.5,near-.5+.001,(32-y1)/32)),
                                  max=vec((x1/32-.5,far-.5,(32-y0)/32)),color=tint))
            parts.append(patch(label+" source face",(l/32-.5,near-.5,(32-b)/32),
                               (r/32-.5,near-.5+.001,(32-t)/32),sid,"XZ","#FFFFFF"))
        model=dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label="Wooden grave cross" if state=="cross1" else "Mossy grave marker",
                   status="draft",referencePrototype=proto,sourcePrototypes=[proto],referenceRsi=rsi,referenceState=state,
                   sourceDirections=1,useEntityRotation=True,parts=parts)
        if state=="cross1":
            model.update(sourceSpriteOffset="0,0",sourceSpriteRotates=True,spriteStates={state:dict(frames=[dict(parts=[p.copy() for p in parts])],delays=[1.])})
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
