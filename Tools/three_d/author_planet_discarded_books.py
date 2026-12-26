"""Build the six mapped book arrangements from their original printed covers and page silhouettes."""
import argparse
import re
import json
from collections import Counter

import numpy as np
from PIL import Image
import yaml

import build_models as bm
import inventory
from author_cash_cutlery import rectangles
from author_planet_floor_litter import RSI, SOURCE
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS = bm.WORLD_SOURCE / "planet_discarded_books.yml"
ART = MODELS.with_name("planet_discarded_books_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetDiscardedBooks"

# Visible page blocks and their top covers, traced on the 32x48 originals.
# Coordinates are half-open. Paint outside these blocks lies on the lowest book.
BLOCKS = {
    "DecorFloorBookPile2": [(6,24,19,34,2),(10,20,18,30,3),(17,22,21,31,2)],
    "DecorFloorBookPile3": [(9,20,25,32,2),(12,19,21,28,3),(20,34,26,44,2)],
    "DecorFloorBookPile5": [(5,20,26,30,2),(5,20,12,28,3),(12,20,19,29,3),(12,29,20,38,2)],
    "DecorFloorBookPile6": [(11,20,26,31,2),(18,19,27,29,3),(8,32,13,42,2)],
    "DecorFloorBookstack1": [(10,26,17,35,2),(17,24,26,34,2)],
    "DecorFloorBookstack2": [(11,22,22,35,2),(11,22,22,32,3)],
}


def main(check):
    sources = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (MODELS,ART)]
    slots = {int(slot) for raw in sources for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    placed = Counter()
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        for g in re.finditer(rb"(?ms)^- proto: (DecorFloorBook(?:Pile|stack)\d+)\r?\n(.*?)(?=^- proto:|\Z)",path.read_bytes()):
            proto = g[1].decode()
            if proto in BLOCKS:
                assert b"    - type: Sprite" not in g[2],path
                placed[proto] += g[2].count(b"  - uid: ")
    assert placed.keys()==BLOCKS.keys() and sum(placed.values())==17
    definitions = inventory.load_yaml((RESOURCES/"Prototypes/CMU14/Entities/Structures/Misc/n14decorports.yml").read_bytes())
    states = {p["id"]:next(c["state"] for c in p["components"] if c["type"]=="Sprite")
              for p in definitions if p.get("id") in BLOCKS}
    meta = json.loads((SOURCE/"meta.json").read_bytes())
    models,art = [],[]
    for proto,blocks in BLOCKS.items():
        assert not any(re.search(rb"(?m)^  - "+proto.encode()+rb"\r?$",raw) for raw in sources),proto
        state = states[proto]
        desc = next(s for s in meta["states"] if s["name"]==state)
        assert desc.get("directions",1)==1 and "delays" not in desc
        pixels = np.array(Image.open(SOURCE/(state+".png")).convert("RGBA"))
        assert pixels.shape==(48,32,4) and not pixels[:16,:,3].any()
        pixels = pixels[16:]
        mask = pixels[:,:,3]>0
        heights = mask.astype(int)
        for x0,y0,x1,y1,level in blocks:
            area = heights[y0-16:y1-16,x0:x1]
            area[:] = np.where(area,np.maximum(area,level),0)
        parts = []
        for level in range(1,heights.max()+1):
            sections = rectangles((heights>=level).astype(int))
            visible = heights==level
            low,high = .003+(level-1)*.055,.003+level*.055
            colors = sorted(map(tuple,pixels[visible,:3]),key=lambda c:sum(map(int,c)))
            cover_color = "#"+bytes(colors[len(colors)//5]).hex().upper()
            paper_color = "#"+bytes(colors[len(colors)*4//5]).hex().upper()
            for i,(rect,_) in enumerate(sections):
                l,t,r,b = rect
                for label,z0,z1,color in (("binding",low,low+.010,cover_color),("pages",low+.010,high-.006,paper_color),
                                          ("upper cover",high-.006,high-.001,cover_color)):
                    parts.append(dict(label=f"book {level} {label} {i+1}",min=vec((l/32-.5,(8-b)/32,z0)),
                                      max=vec((r/32-.5,(8-t)/32,z1)),color=color))
            yy,xx = np.where(visible)
            l,t,r,b = [int(v) for v in (xx.min(),yy.min(),xx.max()+1,yy.max()+1)]
            skin = pixels.copy()
            skin[~visible] = 0
            slot = 33880+len(art)
            assert slot not in slots and slot<=36863,slot
            sid = f"CMU3DPlanetBookSurface{slot}"
            path = TEXTURES/(sid+".png")
            emit(path,bm.surfaces.png_bytes(Image.fromarray(skin[t:b,l:r])),check)
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            parts.append(patch(f"printed cover {level}",(l/32-.5,(8-b)/32,high-.001),(r/32-.5,(8-t)/32,high),sid,"XY","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label=state.replace("_"," "),status="draft",
            sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,referenceState=state,
            useEntityRotation=False,parts=parts))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),"book poses",sum(placed.values()),"placements",len(art),"surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
