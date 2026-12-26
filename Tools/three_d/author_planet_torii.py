"""Trace the Bosenmori cemetery torii, retaining its open gateway and separate ground shadow."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS = bm.WORLD_SOURCE / "planet_torii.yml"
ART = MODELS.with_name("planet_torii_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetTorii"
RSI = "_RMC14/Structures/Furniture/torii.rsi"


def spans(mask):
    """Fill solid wood only behind the painted rows, including the curved beam ends."""
    remaining = mask.copy()
    for y, x in zip(*np.where(mask)):
        if not remaining[y, x]:
            continue
        right = x+1
        while right < 64 and remaining[y, right]:
            right += 1
        bottom = y+1
        while bottom < 64 and remaining[bottom, x:right].all():
            bottom += 1
        remaining[y:bottom, x:right] = False
        yield x, y, right, bottom


def main(check):
    for f in bm.WORLD_SOURCE.glob("*.yml"):
        if f in (MODELS, ART):
            continue
        raw = f.read_bytes()
        if re.search(rb"(?m)^  - RMCTorii\r?$", raw) or re.search(rb"(?m)^  atlasIndex: 2751[0-6]\r?$", raw):
            raise ValueError(f"Torii binding or surface in use by {f}")
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    assert meta["size"] == {"x":64,"y":64} and meta["states"] == [{"name":"torii"},{"name":"shadow"}]
    wood, shade = [np.asarray(Image.open(source/(name+".png")).convert("RGBA")) for name in ("torii","shadow")]
    paint = wood[:,:,3] > 0
    y, x = np.mgrid[:64,:64]
    post = (y >= 22) & ((x < 15) | (x >= 49))
    lantern = (y >= 26) & (x >= 16) & (x < 27)
    # The posts enclose the original two narrow fixtures, with the center left open.
    sections = [
        ("Curved roof", y < 14, -.55, -.05),
        ("Transom", (y >= 14) & (y < 22), -.49, -.11),
        ("West post", post & (x < 32), -.5, -.1),
        ("East post", post & (x >= 32), -.5, -.1),
        ("Lantern", lantern, -.45, -.15),
        ("Rope and pendants", (y >= 22) & ~post & ~lantern, -.33, -.27),
    ]
    parts, art = [], []

    def skin(image, ground=False):
        slot = 27510+len(art)
        prefix = "CMU3DPlanetEnvironmentalSurface" if ground else "CMU3DPlanetToriiSurface"
        sid = prefix+str(slot)
        path = TEXTURES/(sid+".png")
        emit(path,bm.surfaces.png_bytes(Image.fromarray(image)),check)
        art.append(dict(type="cmu3DSurface", id=sid, atlasIndex=slot, texture="/"+path.relative_to(RESOURCES).as_posix()))
        return sid

    assert np.all(sum(mask.astype(int) for _,mask,_,_ in sections)[paint] == 1)
    for label, region, near, far in sections:
        mask = region & paint
        for l,t,r,b in spans(mask):
            sample = np.median(wood[t:b,l:r,:3].reshape(-1,3),axis=0)
            tint = "#" + "".join(f"{int(c):02X}" for c in sample)
            parts.append(dict(label=label+" core",min=vec((l/32-1,near+.001,2-b/32)),
                              max=vec((r/32-1,far-.001,2-t/32)),color=tint))
        rows, cols = np.where(mask)
        l,t,r,b = cols.min(),rows.min(),cols.max()+1,rows.max()+1
        sid = skin(np.where(mask[:,:,None],wood,0)[t:b,l:r])
        for side, plane in (("front",near),("rear",far-.001)):
            parts.append(patch(label+" "+side,(l/32-1,plane,2-b/32),(r/32-1,plane+.001,2-t/32),sid,"XZ","#FFFFFF"))
    assert not shade[:60,:,3].any()
    # The native shader masks the texture before applying material coverage.
    # Preserve the source's one painted opacity on the material instead.
    mask = shade[60:].copy()
    assert set(np.unique(mask[:,:,3])) == {0, 69}
    mask[:,:,3] = np.where(mask[:,:,3], 255, 0)
    parts.append(patch("ground decal",(-1,-.5,.012),(1,-.375,.013),skin(mask,True),"XY","#FFFFFF45"))
    model = dict(type="cmu3DModel",id="CMU3DPlanetTorii",label="Bosenmori cemetery torii",status="draft",
                 sourcePrototypes=["RMCTorii"],referencePrototype="RMCTorii",referenceRsi=RSI,
                 referenceState="torii",sourceDirections=1,useEntityRotation=True,parts=parts)
    emit(MODELS,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} (torii and shadow) {meta['license']}\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for item in bm.load_models(MODELS):
        emit(bm.OUTPUT/(item["id"]+".glb"),bm.glb_bytes(item),check)
    print(len(parts),"parts",len(art),"surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
