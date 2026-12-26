"""Build stamped gold bars and two-faced coins from the sprites on the Hybrisa racks."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, emit, patch, vec
from planet_placed_glb_check import placed_meshes


MODELS = bm.WORLD_SOURCE/"planet_gold_display.yml"
ART = MODELS.with_name("planet_gold_display_art.yml")
TEXTURES = RESOURCES/"Textures/CMU14/ThreeD/PlanetGoldDisplay"
INGOT = "Objects/Materials/ingots.rsi"
COIN = "Objects/Misc/coins.rsi"


def relief(image, coin):
    ink = image[:,:,3] > 0
    assert np.array_equal(image[:,:,3]==255,ink)
    if coin:
        # Preserve the rim and the stamp on the two original die faces.
        interior = np.logical_and.reduce([ink,np.roll(ink,1,0),np.roll(ink,-1,0),
                                          np.roll(ink,1,1),np.roll(ink,-1,1)])
        bright = image[:,:,1]>200
        return [(ink & ~interior,.030,"Coin rim"),(interior & ~bright,.025,"Struck field"),
                (interior & bright,.029,"Raised device")]
    # The dark side faces and the stamped upper faces are separate courses.
    green = image[:,:,1]
    shades = sorted(map(int,np.unique(green[ink])))
    shade = np.searchsorted(shades,green)
    return [(ink & (shade<2),.034,"Lower edges"),(ink & (shade==2),.049,"Bevels"),
            (ink & (shade>2),.065,"Stamped bar faces")]


def main(check):
    taken = {int(n) for file in bm.WORLD_SOURCE.rglob("*.yml") if file!=ART
             for n in re.findall(rb"(?m)^  atlasIndex: (\d+)",file.read_bytes())}
    art,models,credits,originals = [],[],[],{}
    for rsi,states,bindings in ((INGOT,("gold","gold_2","gold_3"),("IngotGold","IngotGold1")),
                                (COIN,("coinGold_1","coinGold_2"),("TreasureCoinGold",))):
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/"meta.json").read_bytes())
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
        poses = {}
        for state in states:
            assert {"name":state} in meta["states"]
            image = np.asarray(Image.open(folder/(state+".png")).convert("RGBA"))
            originals[state] = image
            parts = []
            for mask,height,label in relief(image,rsi==COIN):
                if not mask.any():
                    continue
                y,x = np.where(mask)
                left,top,right,bottom = x.min(),y.min(),x.max()+1,y.max()+1
                side = "#"+np.median(image[mask,:3],axis=0).astype(np.uint8).tobytes().hex().upper()
                for (l,t,r,b),_ in rectangles(mask.astype(int)):
                    parts.append(dict(label=label,min=vec((l/32-.5,.5-b/32,0)),
                                      max=vec((r/32-.5,.5-t/32,height-.001)),color=side))
                slot = 36400+len(art)
                assert slot not in taken and slot<=36863
                surface = "CMU3DPlanetGoldDisplaySurface"+str(slot)
                file = TEXTURES/(surface+".png")
                face = image.copy()
                face[~mask] = 0
                emit(file,bm.surfaces.png_bytes(Image.fromarray(face[top:bottom,left:right])),check)
                art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                                texture="/"+file.relative_to(RESOURCES).as_posix()))
                parts.append(patch(label+" print",(left/32-.5,.5-bottom/32,height-.001),
                                   (right/32-.5,.5-top/32,height),surface,"XY","#FFFFFF"))
            poses[state] = dict(frames=[dict(parts=parts)],delays=[1.])
        for prototype in bindings:
            reference = states[-1] if prototype=="IngotGold" else states[0]
            models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+prototype,label=prototype,status="draft",
                               sourcePrototypes=[prototype],referencePrototype=prototype,referenceRsi=rsi,
                               referenceState=reference,sourceDirections=1,sourceSpriteRotates=True,
                               useEntityRotation=True,sourceSpriteOffset="0,0",placement="surface",
                               parts=deepcopy(poses[reference]["frames"][0]["parts"]),spriteStates=deepcopy(poses)))
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt","\n".join(credits).encode(),check)
    y,x = np.indices((32,32))
    centers = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    for model in bm.load_models(MODELS):
        name = model["id"]+".glb"
        emit(bm.OUTPUT/name,bm.glb_bytes(model),check)
        if check:
            for state in model["spriteStates"]:
                nodes,trace = placed_meshes(GLB_STAGE/name,standalone=True,scene_name=state)
                h,rgba = trace(nodes[None],centers,highest=True,srgb_factors=True)
                src = originals[state].reshape(-1,4)
                painted = src[:,3]>0
                assert np.array_equal(np.isfinite(h),painted) and np.array_equal(rgba[painted],src[painted]),(name,state)
                print(name,state,np.isfinite(h).sum(),"source pixels")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
