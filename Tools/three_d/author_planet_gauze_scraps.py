"""Form the used gauze and crumpled paper scraps from the mapped CM13 poses."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec
import inventory

MODELS = bm.WORLD_SOURCE / "planet_gauze_scraps.yml"
ART = MODELS.with_name("planet_gauze_scraps_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetGauzeScraps"
DEFS = bm.ROOT / "Resources/Prototypes/_RMC14/Entities/Objects/Misc/bandage_props.yml"
PATTERN = rb"(?m)^- proto: (RMCDirtBandageProp\d*|RMCPaperScrapProp)\r?$"


def main(check):
    mapped = {p.decode() for path in (RESOURCES/"Maps").rglob("*.yml")
              for p in re.findall(PATTERN,path.read_bytes())}
    records = {p["id"]:p for p in inventory.load_yaml(DEFS.read_bytes())}
    base = inventory.component_map(records["RMCDirtBandageProp"])["Sprite"]
    rsi = base["sprite"]
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/"meta.json").read_bytes())
    raw = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (MODELS,ART)]
    existing = {uid.decode() for f in raw for uid in re.findall(rb"(?m)^  - (RMCDirtBandageProp\d*|RMCPaperScrapProp)\r?$",f)}
    assert mapped.isdisjoint(existing)
    taken = {int(i) for f in raw for i in re.findall(rb"(?m)^  atlasIndex: (\d+)", f)}
    models, art = [], []
    for proto in sorted(mapped):
        record = records[proto]
        sprite = inventory.component_map(record).get("Sprite") or inventory.component_map(records[record["parent"]])["Sprite"]
        state = sprite["state"]
        assert {"name":state} in meta["states"]
        pixels = np.array(Image.open(folder/(state+".png")).convert("RGBA"))
        mask = pixels[:,:,3]>0
        assert pixels.shape == (32,32,4) and set(np.unique(pixels[:,:,3])) == {0,255}
        # Each strip is one layer of fabric. The tucked ends and crumpled
        # centers are raised where the original shows one strip over another.
        ys, xs = np.where(mask)
        x, y = np.indices((32,32))[::-1]
        x, y = x-xs.min(), y-ys.min()
        folds = {"band_2":(x>=5)&(y<5), "band_5":(y>=2)&(y<=5),
                 "band_6":(y>=2)&(y<=5), "band_7":(x<12)&(y>=3)}
        folded = mask & folds.get(state,False)
        parts = []
        for level,visible in enumerate((mask & ~folded,folded)):
            if not visible.any():
                continue
            thickness = .011 if proto=="RMCPaperScrapProp" else .018
            low, high = level*thickness, (level+1)*thickness
            for (l,t,r,b),_ in rectangles((mask if level==0 else visible).astype(int)):
                parts.append(dict(label="Cut edge",min=vec((l/32-.5,.5-b/32,low)),
                                  max=vec((r/32-.5,.5-t/32,high-.001)),color="#71675C"))
            yy, xx = np.where(visible)
            l,t,r,b = map(int,(xx.min(),yy.min(),xx.max()+1,yy.max()+1))
            skin = pixels.copy()
            skin[~visible]=0
            slot = 34440+len(art)
            assert slot not in taken and slot<=36863
            surface = f"CMU3DPlanetScrapSurface{slot}"
            file = TEXTURES/(surface+".png")
            emit(file,bm.surfaces.png_bytes(Image.fromarray(skin[t:b,l:r])),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            parts.append(patch("Original scrap face",(l/32-.5,.5-b/32,high-.001),
                               (r/32-.5,.5-t/32,high),surface,"XY","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label=record.get("name","Dirty bandages"),
                           status="draft",referencePrototype=proto,sourcePrototypes=[proto],referenceRsi=rsi,
                           referenceState=state,useEntityRotation=True,placement="surface",parts=parts))
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{rsi} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),"gauze and paper poses,",len(art),"source surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
