"""Reproduce the paired tower-cap stems and short branch from the original produce print."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS = bm.WORLD_SOURCE / "planet_towercap.yml"
ART = MODELS.with_name("planet_towercap_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetTowercap"
RSI = "Objects/Specific/Hydroponics/towercap.rsi"


def main(check):
    others = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (ART,MODELS)]
    slots = {int(s) for raw in others for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    assert not any(re.search(rb"(?m)^  - Log\r?$", raw) for raw in others)
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert {"name":"produce"} in meta["states"]
    original = np.asarray(Image.open(folder/"produce.png").convert("RGBA"))
    mask = original[:,:,3]>0
    assert original.shape==(32,32,4) and set(np.unique(original[:,:,3]))=={0,255}
    y,x = np.mgrid[:32,:32]
    # Both long stems run south-west. Their shaded seam separates the two
    # rounded crowns. The short branch at x+y<25 remains on the first course.
    s = x+y
    radial = np.minimum(np.abs(s-28),np.abs(s-36))
    tiers = mask.astype(int) + (mask & (radial<=2)) + (mask & (radial<=1))
    parts,art = [],[]
    for level,(low,high) in enumerate(((0,.067),(.067,.117),(.117,.139)),1):
        for (l,t,r,b),_ in rectangles((tiers>=level).astype(int)):
            # The south end of the longer stem can rest on a narrow rim
            # even when the sprite pivot is over the open well.
            if level == 1 and l == 11 and b == 28 and r == 12:
                parts.append(dict(label="Long stem cut end",min=vec((l/32-.5,.5-b/32,low)),
                                  max=vec((r/32-.5,.5-(b-1)/32,high-.001)),color="#62462F"))
                b -= 1
            parts.append(dict(label="Bark",min=vec((l/32-.5,.5-b/32,low)),
                              max=vec((r/32-.5,.5-t/32,high-.001)),color="#62462F"))
        cut = original.copy()
        cut[tiers!=level]=0
        slot=34610+level
        assert slot not in slots
        sid=f"CMU3DPlanetTowercapSurface{slot}"
        file=TEXTURES/(sid+".png")
        emit(file,bm.surfaces.png_bytes(Image.fromarray(cut)),check)
        art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
        parts.append(patch("Cut ends and bark",(-.5,-.5,high-.001),(.5,.5,high),sid,"XY","#FFFFFF"))
    model=dict(type="cmu3DModel",id="CMU3DPlanetTowercapLog",status="draft",label="Tower-cap log",
               referencePrototype="Log",sourcePrototypes=["Log"],referenceRsi=RSI,referenceState="produce",
               sourceDirections=1,placement="surface",sourceSpriteRotates=True,useEntityRotation=True,
               sourceSpriteOffset="0,0",supportProbePart="Long stem cut end",
               parts=parts,spriteStates={"produce":dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
    emit(MODELS,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    checked,=bm.load_models(MODELS)
    emit(bm.OUTPUT/(checked["id"]+".glb"),bm.glb_bytes(checked),check)
    print(len(parts),"tower-cap parts;",int(mask.sum()),"source texels")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
