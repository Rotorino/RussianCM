"""Charon landing signs with the original mapped offsets and backing geometry."""
from copy import deepcopy
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, GLB_STAGE, emit, patch, vec
from author_planet_landing_signs import rectangles, fit_mount
from planet_placed_glb_check import placed_meshes

MODELS = bm.WORLD_SOURCE / "planet_charon_signs.yml"
ART = MODELS.with_name("planet_charon_signs_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonSigns"
RSI = "CMU14/Structures/CharonsCrucible/landing_signs.rsi"
# Prototype suffix, state, original sprite offset, top and bottom of housing.
SIGNS = (
    ("CharonSign", "charon_sign", (.5,.75), 18,52),
    ("CharonSignLasalleBionational", "charon_sign_lasalle", (.40625,.59375), 16,49),
    ("LasalleBionationalSign", "lasalle_bio_sign", (.59375,.59375), 19,48),
    ("SeegsonSignDamaged", "seegson_d", (.5,.5), 39,54),
    ("SeegsonSignDamagedAsh", "seegson_a", (.5,.5), 39,54),
)


def body(pixels, top, bottom, baseline):
    opaque = pixels[:,:,3]==255
    parts = []
    for name,t,b,depth in (("Upper fittings",0,top,2),("Sign casing",top,bottom,4),
                           ("Mounting frame",bottom,64,3)):
        # A solid return extends north: its upper surface projects into pixels
        # above its front. Keep the entire return inside the opaque original.
        mask = opaque.copy()
        for shift in range(1,depth+1):
            mask[shift:] &= opaque[:-shift]
        mask[:max(t,depth)] = False
        mask[b:] = False
        for l,y,r,end in rectangles(mask):
            sample = pixels[y:end,l:r,:3].reshape(-1,3)
            shade = sample[np.argmin(sample.astype(int).sum(axis=1))]
            parts.append(dict(label=name,min=vec(((l-32)/32,.001,(baseline-end)/32)),
                              max=vec(((r-32)/32,depth/32,(baseline-y)/32)),
                              color="#"+bytes(shade).hex().upper()))
    return parts


def build(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert {s["name"] for s in meta["states"]} == {s[1] for s in SIGNS}
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    art, models = [], []
    for suffix,state,offset,top,bottom in SIGNS:
        proto = "CMUCharonsCrucibleLzSign"+suffix
        image = Image.open(folder/(state+".png")).convert("RGBA")
        pixels = np.array(image)
        assert image.size == (64,64) and set(np.unique(pixels[:,:,3])) == {0,255}
        l,t,r,base = image.getbbox()
        parts = body(pixels,top,bottom,base)
        def face(label, start, end, low, high, axis):
            slot = 30625 + len(art)
            assert slot not in used and slot < 30650
            surface = f"CMU3DCharonLandingSignFace{slot}"
            path = DIR/(surface+".png")
            emit(path,bm.surfaces.png_bytes(image.crop((l,start,r,end))),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                            texture="/"+path.relative_to(RESOURCES).as_posix()))
            parts.append(patch(label,((l-32)/32,*low),((r-32)/32,*high),surface,axis,"#FFFFFF"))

        if state == "lasalle_bio_sign":
            # Recess the lower rail behind the warning cone. The three rows
            # at the toes wrap onto the two printed flanges under the rim.
            inset = 3/32
            for part in parts:
                if part["label"] != "Mounting frame":
                    continue
                for key in ("min","max"):
                    x,y,z = map(float,part[key].split(","))
                    # Continue the two uprights through to the underside of the housing.
                    top_edge = key == "max" and z == (base-bottom)/32
                    part[key] = vec((x,y+inset,z if top_edge else max(0,z-inset)))
            parts = [p for p in parts if float(p["max"].split(",")[2]) > 0]
            face("Upper sign",t,bottom,(0,(base-bottom)/32),(.001,(base-t)/32),"XZ")
            face("Recessed lower frame",bottom,base-3,(inset,0),(inset+.001,(base-bottom-3)/32),"XZ")
            face("Foot plates",base-3,base,(0,.0002),(inset,.00094),"XY")
        else:
            face("Original lettering and frame",t,base,(0,0),(.001,(base-t)/32),"XZ")
        # Rise along the stock projection so the sign remains on its painted
        # pixels while clearing the platform cap or the sparse grass below.
        if state == "charon_sign":
            fit_mount(parts,pixels,base,(13, ((-14.5,4),(-.5,4),(14.5,4))),support_z=.39,shoe="Platform shoe")
        elif state == "seegson_a":
            fit_mount(parts,pixels,base,(5, ((-13.5,3),(13.5,3))))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanetLz"+suffix,label=state.replace("_"," "),
                           status="draft",sourcePrototypes=[proto],referencePrototype=proto,
                           referenceRsi=RSI,referenceState=state,sourceDirections=1,
                           useEntityRotation=True,sourceSpriteOffset=vec(offset),sourceSpriteRotates=True,
                           groundOffset=vec((offset[0],offset[1]+(32-base)/32)),rotateGroundOffset=True,
                           parts=deepcopy(parts),spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1.])}))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(DIR/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        path = GLB_STAGE/(model["id"]+".glb")
        emit(path,bm.glb_bytes(model),check)
        im = Image.open(folder/(model["referenceState"]+".png")).convert("RGBA")
        baseline = im.getbbox()[3]
        y,x = np.mgrid[:64,:64]
        rays = np.column_stack(((x.ravel()-31.5)/32,(y.ravel()+.5-baseline)/32))
        roots,trace = placed_meshes(path,standalone=True)
        depth,rgba = trace(roots[None],rays,oblique=True)
        ref = np.array(im).reshape(-1,4)
        hit = np.isfinite(depth)
        assert np.array_equal(hit,ref[:,3]>0) and np.array_equal(rgba[hit],ref[hit]),model["id"]
        print(model["id"],len(model["parts"]),hit.sum())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
