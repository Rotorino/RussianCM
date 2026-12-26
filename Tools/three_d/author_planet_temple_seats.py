"""Author Charon's carved bench ends from their original RSI poses."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, GLB_STAGE, emit, patch, vec
from author_planet_landing_signs import rectangles
from planet_placed_glb_check import placed_meshes

MODELS = bm.WORLD_SOURCE / "planet_temple_seats.yml"
ART = MODELS.with_name("planet_temple_seats_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetTempleSeats"
PROTO = "CMUCharonsCruciblePropEngineerRuinsBenchEnd"
RSI = "CMU14/Structures/CharonsCrucible/engineerbench.rsi"
STATE = "stonebench1"


def seat(image, i, register):
    a = np.asarray(image)
    opaque = a[:,:,3]==255
    parts = []
    # The front lip ends seven pixels above the floor. In the rear view
    # the bench continues through the tile boundary, concealing its foot.
    rise = 0 if i==1 else 7
    top = rise+3
    keep = opaque.copy()
    keep[32-top:] = False
    for x,y,r,b in rectangles(keep):
        # Use a separate top veneer. The apron underneath follows the
        # clipped corners without filling transparent chips in the source.
        parts.append(patch("Carved slab",((x-16)/32,(16-b-top)/32,(top-.03125)/32),
                           ((r-16)/32,(16-y-top)/32,top/32),
                           register(image.crop((x,y,r,b))),"XY","#FFFFFF"))
    for depth in range(1,4):
        keep &= np.roll(opaque,-depth,axis=0)
        for x,y,r,b in rectangles(keep):
            parts.append(dict(label="Stone apron",min=vec(((x-16)/32,max(-.5+.03125/32,(16-b-top)/32),(top-depth)/32)),
                              max=vec(((r-16)/32,(16-y-top)/32,(top-depth+(.96875 if depth==1 else 1))/32)),
                              color="#353535"))
    keep = opaque.copy()
    keep[:32-top] = False
    for x,y,r,b in rectangles(keep):
        parts.append(patch("Chiseled face",((x-16)/32,-.5,(32-b)/32),
                           ((r-16)/32,-.5+.03125/32,(32-y)/32),
                           register(image.crop((x,y,r,b))),"XZ","#FFFFFF"))
    # Only the leg projects into the space below the slab.
    keep[:32-rise] = False
    for x,y,r,b in rectangles(keep):
        parts.append(dict(label="Foot",min=vec(((x-16)/32,-.5+.03125/32,(32-b)/32)),
                          max=vec(((r-16)/32,-.3125,(32-y)/32)),color="#343434"))
    assert np.all(a[(a[:,:,3]!=0)&~opaque]==[9,9,9,84])
    for x,y,r,b in rectangles(a[:,:,3]==84):
        parts.append(dict(label="Cast shadow",min=vec(((x-16)/32,(16-b)/32,.001)),
                          max=vec(((r-16)/32,(16-y)/32,.003)),color="#09090954",singleSided=True))
    return parts


def build(check):
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f!=ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    models,art,credits,refs,cache = [],[],{}, {},{}
    def register(image):
        key = image.size,image.tobytes()
        if key not in cache:
            slot = 28488+len(art)
            assert slot not in used and slot<29000,slot
            surface = f"CMU3DPlanetTempleSeatSurface{slot}"
            path = DIR/(surface+".png")
            emit(path,bm.surfaces.png_bytes(image),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                            texture="/"+path.relative_to(RESOURCES).as_posix()))
            cache[key] = surface
        return cache[key]
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    credits[RSI] = f"{RSI} ({meta['license']})\n{meta['copyright']}\n"
    assert meta["states"]==[dict(name=STATE,directions=4)]
    sheet = Image.open(folder/(STATE+".png")).convert("RGBA")
    ids = [f"CMU3DPlanetTempleSeat{i}" for i in range(4)]
    for i,uid in enumerate(ids):
        x,y = i%2*32,i//2*32
        image = sheet.crop((x,y,x+32,y+32))
        models.append(dict(type="cmu3DModel",id=uid,label=f"Carved stone bench end {i}",status="draft",
                           sourcePrototypes=[] if i else [PROTO],referencePrototype=PROTO,referenceRsi=RSI,
                           referenceState=STATE,sourceDirections=4,referenceDirection=i,directionalModels=ids,
                           sourcePinnedFacing=True,parts=seat(image,i,register)))
        refs[uid] = image
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(DIR/"LICENSE.txt","\n".join(credits.values()).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        uid = model["id"]
        path = GLB_STAGE/(uid+".glb")
        emit(path,bm.glb_bytes(model),check)
        im = refs[uid]
        y,x = np.indices((32,32))
        rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
        roots,trace = placed_meshes(path,standalone=True)
        depth,c = trace(roots[None],rays,oblique=True,srgb_factors=True)
        ref = np.asarray(im).reshape(-1,4)
        hit = np.isfinite(depth)
        assert np.array_equal(hit,ref[:,3]>0) and np.array_equal(c[hit],ref[hit]), (uid,np.where((c!=ref).any(axis=1)&hit)[0][:12])
    print(len(models),len(art),sum(len(m["parts"]) for m in models))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
