"""Author the remaining mapped cave-board source poses using the Garrison timber profile."""
import argparse
from collections import Counter
import json
import re

import numpy as np
from PIL import Image, ImageDraw
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_planks import box, serialize, RSI, SOURCE
from author_planet_terrain_flora import RESOURCES, emit

MODELS = bm.WORLD_SOURCE/"planet_cave_planks.yml"
ART = MODELS.with_name("planet_cave_planks_art.yml")
TEXTURES = RESOURCES/"Textures/CMU14/ThreeD/PlanetCavePlanks"
# Upper-board perimeter and hidden lower-board continuation, in source pixels.
# The painted footprint is authoritative everywhere, including transparent gaps.
NORTH = ([(8,0),(20,0),(20,20),(8,20)],[(10,11),(22,11),(22,31),(10,31)])
WEST = ([(0,7),(21,7),(21,18),(0,18)],[(10,11),(31,11),(31,23),(10,23)])
BOARDS = {
    1:NORTH,
    5:([(6,3),(17,0),(24,19),(11,21)],[(12,11),(24,11),(24,31),(12,31)]),
    6:([(10,1),(22,1),(22,21),(10,21)],[(12,11),(24,15),(17,31),(5,28)]),
    7:([(4,7),(19,12),(16,24),(0,19)],[(11,11),(29,8),(31,19),(13,22)]),
    9:WEST,
    12:([(10,12),(31,12),(31,23),(10,23)],[(0,9),(19,5),(22,16),(2,21)]),
    13:NORTH,
    15:([(16,10),(27,15),(19,31),(8,26)],[(11,1),(23,1),(23,22),(11,22)]),
    16:([(11,1),(23,1),(23,20),(11,20)],[(11,12),(23,15),(20,31),(6,28)]),
    20:([(12,3),(31,8),(28,20),(8,15)],[(0,11),(21,11),(21,22),(0,22)]),
    21:WEST,
}


def footprint(points):
    image = Image.new("1",(32,32))
    ImageDraw.Draw(image).polygon(points,fill=1)
    return np.array(image)


def main(check):
    counts=Counter()
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        for group in re.finditer(rb"(?ms)^- proto: DecorFloorBoard(\d+)\r?\n(.*?)(?=^- proto:|\Z)",path.read_bytes()):
            n = int(group[1])
            if n in BOARDS:
                assert b"    - type: Sprite" not in group[2],path
                counts[n]+=group[2].count(b"  - uid: ")
    assert counts.keys()==BOARDS.keys()
    protos=RESOURCES/"Prototypes/CMU14/Entities/Structures/Misc/n14decorports.yml"
    states={int(n):s for n,s in re.findall(r"(?ms)^  id: DecorFloorBoard(\d+)\s.*?state: (\S+)",protos.read_text())}
    meta=json.loads((SOURCE/"meta.json").read_bytes())
    desc={s["name"]:s for s in meta["states"]}
    others=[p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (ART,MODELS)]
    occupied={int(slot) for raw in others for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    art,models=[],[]
    for n,(upper_shape,lower_shape) in sorted(BOARDS.items()):
        proto=f"DecorFloorBoard{n}"
        assert not any(re.search(rb"(?m)^  - "+proto.encode()+rb"\r?$",raw) for raw in others),proto
        state=states[n]
        assert desc[state].get("directions",1)==1 and "delays" not in desc[state]
        with Image.open(SOURCE/(state+".png")) as img:
            rgba=np.array(img.convert("RGBA"))
        assert rgba.shape==(32,32,4) and set(np.unique(rgba[:,:,3]))=={0,255}
        painted=rgba[:,:,3]>0
        upper=painted & footprint(upper_shape)
        lower=painted & ~upper
        layers=(("lower timber",lower,lower | (painted & footprint(lower_shape)),.004,.040),
                ("crossing timber",upper,upper,.040,.076))
        parts=[]
        for label,visible,body,z0,z1 in layers:
            colors=sorted({tuple(pixel) for pixel in rgba[visible,:3]},key=sum)
            edge="#"+bytes(colors[len(colors)//3]).hex().upper()
            for i,(rect,_) in enumerate(rectangles(body.astype(int))):
                parts.append(box(f"{label} section {i+1}",rect,z0,z1-.001,edge))
            ys,xs=np.where(visible)
            rect=(int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1))
            pixels=rgba.copy()
            pixels[~visible]=0
            patch=Image.fromarray(pixels).crop(rect)
            slot=33820+len(art)
            assert slot not in occupied and slot<=36863,slot
            surface=f"CMU3DPlanetCavePlankSurface{slot}"
            path=TEXTURES/(surface+".png")
            emit(path,bm.surfaces.png_bytes(patch),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            parts.append(box(label+" original grain",rect,z1-.001,z1,"#FFFFFF",surface))
        models.append(dict(type="cmu3DModel",id=f"CMU3DPlanetCaveFloorBoard{n}",label="Loose cave floor planks "+str(n),
                           status="draft",sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,
                           referenceState=state,useEntityRotation=False,parts=parts))
    emit(MODELS,yaml.safe_dump(serialize(models),sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(f"{sum(counts.values())} placements, {len(models)} poses, {len(art)} timber surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
