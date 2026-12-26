"""Model two standing and two fallen bottles in the glass_5 floor sprite."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_floor_litter import RSI, SOURCE
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS = bm.WORLD_SOURCE / "planet_discarded_glass.yml"
ART = MODELS.with_name("planet_discarded_glass_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetDiscardedGlass"
PROTO = "DecorFloorGlass5"


def bottles():
    image = np.array(Image.open(SOURCE/"glass_5.png").convert("RGBA"))
    y,x = np.indices(image.shape[:2])
    visible = image[:,:,3]>0
    amber = visible & (x>=23) & (y<33)
    standing = visible & (x>=17) & (y<32) & ~amber
    loose = visible & ~amber & ~standing
    front = loose & ((y>=35) | ((y>=33) & (x>=16)))
    # Preserve the length of the fallen bottles along the floor and give their
    # rims a lower vertical profile than the foreshortened artwork.
    return image,[("upright brown bottle",standing,1.),("upright amber bottle",amber,1.),
                  ("fallen left bottle",loose & ~front,.50),("fallen front bottle",front,.50)]


def main(check):
    meta=json.loads((SOURCE/"meta.json").read_bytes())
    assert next(s for s in meta["states"] if s["name"]=="glass_5")=={"name":"glass_5"}
    sources=[p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (ART,MODELS)]
    assert not any(re.search(rb"(?m)^  - DecorFloorGlass5\r?$",raw) for raw in sources)
    slots={int(s) for raw in sources for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    count=0
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        for g in re.finditer(rb"(?ms)^- proto: DecorFloorGlass5\r?\n(.*?)(?=^- proto:|\Z)",path.read_bytes()):
            assert b"    - type: Sprite" not in g[1],path
            count+=g[1].count(b"  - uid: ")
    assert count==6
    parts,art=[],[]
    image,groups=bottles()
    assert np.array_equal(sum(mask.astype(int) for _,mask,_ in groups),image[:,:,3]>0)
    for idx,(name,mask,scale) in enumerate(groups):
        yy,xx=np.where(mask)
        l,t,r,b=map(int,(xx.min(),yy.min(),xx.max()+1,yy.max()+1))
        front_y=(24-b)/32
        slot=33905+idx
        assert slot not in slots and slot<=36863
        sid=f"CMU3DPlanetBottleSurface{slot}"
        path=TEXTURES/(sid+".png")
        skin=image.copy()
        skin[~mask]=0
        emit(path,bm.surfaces.png_bytes(Image.fromarray(skin[t:b,l:r])),check)
        art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
        # Step the back cross-section inward at the shoulder and at the neck.
        # Only contiguous painted intervals create glass, preserving the gaps.
        runs={}
        for row in range(t,b):
            runs_in_row=np.flatnonzero(np.diff(np.r_[False,mask[row],False])).reshape(-1,2)
            for x0,x1 in runs_in_row:
                width=x1-x0
                color="#"+bytes(image[row,x0+(width-1)//2,:3]).hex().upper()
                depth=min(width,(r-l),(r-l)*.80 if scale==1. else (b-t)*.70)/32
                for band,(inset,d0,d1) in enumerate(((0,0,.68),(.13,.68,.93),(.28,.93,1.))):
                    key=(int(x0),int(x1),color,depth,band)
                    spans=runs.setdefault(key,[])
                    if spans and spans[-1][1]==row:
                        spans[-1][1]=row+1
                    else:
                        spans.append([row,row+1])
        for (x0,x1,color,depth,band),spans in runs.items():
            inset,d0,d1=((0,0,.68),(.13,.68,.93),(.28,.93,1.))[band]
            edge=inset*(x1-x0)
            for row,end in spans:
                parts.append(dict(label=f"{name} glass {len(parts)+1}",
                    min=vec(((x0+edge)/32-.5,front_y+.001+d0*depth,(b-end)*scale/32)),
                    max=vec(((x1-edge)/32-.5,front_y+.001+d1*depth,(b-row)*scale/32)),color=color))
        parts.append(patch(name+" source face",(l/32-.5,front_y,0),(r/32-.5,front_y+.001,(b-t)*scale/32),sid,"XZ","#FFFFFF"))
    model=dict(type="cmu3DModel",id="CMU3DPlanet"+PROTO,referencePrototype=PROTO,sourcePrototypes=[PROTO],
               referenceRsi=RSI,referenceState="glass_5",label="Discarded brown glass bottles",status="draft",useEntityRotation=False,parts=parts)
    emit(MODELS,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    loaded,=bm.load_models(MODELS)
    emit(bm.OUTPUT/(loaded["id"]+".glb"),bm.glb_bytes(loaded),check)
    print(count,"placements;",sum(int(mask.sum()) for _,mask,_ in groups),"source pixels")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
