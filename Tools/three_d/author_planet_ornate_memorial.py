"""Rebuild the Charon memorial from the stock CC0 ornate statue."""
import argparse
import json

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_landing_signs import rectangles
from author_planet_terrain_flora import emit, patch, vec

RSI = "Structures/Decoration/statue-ornate-clown.rsi"
OWNER = "StatueOrnateClown"
MODEL = "CMU3DPlanetOrnateClown"
PAINT = "CMU3DPlanetOrnateClownFace"
SLOT = 36024
BASELINE = 41


def sculpture(rgba):
    opaque = rgba[:,:,3] == 255
    # Depth in source pixels. Rear returns stay inside the opaque silhouette
    # in both a front view and the oblique sprite projection.
    rows,cols = np.mgrid[:48,:32]
    zones = [
        ("Raised arm", (cols>=22) & (rows<12), 3),
        ("Lower arm", (cols<10) & (rows>=10) & (rows<18), 3),
        ("Cap bells", rows<4, 4),
        ("Face", rows<8, 5),
        ("Ruff and shoulders", rows<12, 6),
        ("Tunic", rows<17, 7),
        ("Pantaloons", rows<23, 5),
        ("Upper stone rim", rows<26, 15),
        ("Boots and carving", rows<32, 14),
        ("Gold corner posts", (cols<5) | (cols>=26), 16),
        ("Stone ledge", rows<35, 16),
        ("Inscription", rows<40, 14),
        ("Footing", rows<41, 16),
    ]
    remaining = opaque.copy()
    parts = []
    for label, region, depth in zones:
        face = remaining & region
        remaining &= ~region
        # Step the hidden depth in bands to keep the model within the native part budget.
        safe = opaque.copy()
        allowed = np.zeros_like(rows)
        for i in range(1,depth+1):
            safe[:i] = False
            safe[i:] &= opaque[:-i]
            if i in (1, 3, 6, depth):
                allowed[safe & face] = i
        for d in range(1,depth+1):
            for l,t,r,b in rectangles(allowed==d):
                pixels = rgba[t:b,l:r,:3].reshape(-1,3)
                shade = pixels[np.argmin(pixels.astype(int).sum(1))]
                parts.append(dict(label=label, min=vec(((l-16)/32,.001,(BASELINE-b)/32)),
                                  max=vec(((r-16)/32,d/32,(BASELINE-t)/32)),
                                  color="#"+bytes(shade).hex().upper()))
    assert not remaining.any()
    parts.append(patch("Original gold and stone face",(-.5,0,0),(.5,.001,BASELINE/32),PAINT,"XZ","#FFFFFF"))
    for l,t,r,b in rectangles(rgba[:,:,3]==109):
        parts.append(dict(label="Ground shadow", min=vec(((l-16)/32,(BASELINE-b)/32,.006)),
                          max=vec(((r-16)/32,(BASELINE-t)/32,.008)), color="#0000006D",singleSided=True))
    assert len(parts)<=128, len(parts)
    return parts


def main(check):
    source = bm.resource_file(RSI)
    metadata = json.loads((source/"meta.json").read_bytes())
    rgba = np.asarray(Image.open(source/"icon.png").convert("RGBA"))
    assert rgba.shape==(48,32,4) and set(np.unique(rgba[:,:,3]))=={0,109,255}
    assert not rgba[rgba[:,:,3]==109,:3].any()
    face = Image.fromarray(np.where(rgba[:,:,3:]==255,rgba,0)[:BASELINE])
    resources = bm.ROOT/"Content.CMU/Resources"
    folder = resources/"Textures/CMU14/ThreeD/PlanetMemorial"
    emit(folder/"face.png",bm.surfaces.png_bytes(face),check)
    credit = f"{RSI} ({metadata['license']})\n{metadata['copyright']}\n{metadata['source']}\n"
    emit(folder/"LICENSE.txt",credit.encode(),check)
    art = dict(type="cmu3DSurface",id=PAINT,atlasIndex=SLOT,
               texture="/Textures/CMU14/ThreeD/PlanetMemorial/face.png")
    model = dict(type="cmu3DModel",id=MODEL,label="Ornate clown memorial",status="draft",
                 sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=RSI,
                 referenceState="icon",# Source offset of +10 px is included in the -7 px plinth position.
                 placement="floor",groundOffset="0, -0.21875",useEntityRotation=True,
                 rotateGroundOffset=True,parts=sculpture(rgba),
                 description="AftrLite, CC0-1.0. Inferred stone and gold depth. Original translucent shadow on the floor.")
    path = bm.WORLD_SOURCE/"planet_ornate_memorial.yml"
    emit(path,yaml.safe_dump([model,art],sort_keys=False).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    verified, = bm.load_models(path)
    emit(bm.OUTPUT/(MODEL+".glb"),bm.glb_bytes(verified),check)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
