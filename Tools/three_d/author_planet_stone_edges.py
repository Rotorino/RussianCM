"""Carved stone platform edges and corners on Charon, in source direction order."""
import argparse
import json
import re

import numpy as np
import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, emit, patch
from author_planet_kutjevo_edge import regions
from planet_placed_glb_check import placed_meshes

MODELS = bm.WORLD_SOURCE/"planet_stone_edges.yml"
ART = MODELS.with_name("planet_stone_edges_art.yml")
DIR = RESOURCES/"Textures/CMU14/ThreeD/PlanetStoneEdges"
RSI = "CMU14/Structures/CharonsCrucible/platforms.rsi"
STATES = {"CMUPlatformEngineerStone":"engineer_stone_wall",
          "CMUPlatformCornerEngineerStone":"engineer_stone_deco"}


def profile(img):
    a = np.asarray(img)[:,:,3]
    assert set(np.unique(a))=={0,255}
    y,x = np.indices(a.shape)
    top,left,bottom,right = img.getbbox()[1],img.getbbox()[0],img.getbbox()[3],img.getbbox()[2]
    # Same nominal tread height as the volcanic edges. The exposed northern
    # face has five more rows than the opposite cap, forming a stepped riser.
    height = np.full(a.shape,.19)
    if top==0 and bottom==11:
        height -= .03*np.clip(y-5,0,5)
    elif top==26:
        height -= np.where(y==31,.015,0.)
    elif bottom-top==32:
        height -= np.where(x==(0 if left==0 else 31),.015,0.)
    return np.where(a,height,0.)


def build(check):
    used = {int(n) for p in bm.WORLD_SOURCE.parent.rglob("*.yml") if p!=ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",p.read_bytes())}
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    surfaces,models,lookup,refs = [],[],{},{}
    def register(im):
        key = im.size,im.tobytes()
        if key not in lookup:
            slot = 30875+len(surfaces)
            assert slot not in used and slot<31000,slot
            surface = f"CMU3DPlanetStoneEdgeFace{slot}"
            path = DIR/(surface+".png")
            emit(path,bm.surfaces.png_bytes(im),check)
            surfaces.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            lookup[key] = surface
        return lookup[key]
    for proto,state in STATES.items():
        assert {"name":state,"directions":8} in meta["states"]
        sheet = Image.open(folder/(state+".png")).convert("RGBA")
        assert sheet.size==(96,96)
        ids = ["CMU3DPlanet"+proto[3:]+str(i) for i in range(8)]
        for i,uid in enumerate(ids):
            l,t = i%3*32,i//3*32
            img = sheet.crop((l,t,l+32,t+32))
            grid = profile(img)
            parts = []
            for x,y,r,b in regions(grid[None]):
                if grid[y,x]==0:
                    continue
                crop = img.crop((x,y,r,b))
                assert crop.getchannel("A").getextrema()==(255,255)
                parts.append(patch(f"Stone band {x}.{y}",(x/32-.5,.5-b/32,0),
                                   (r/32-.5,.5-y/32,float(grid[y,x])),register(crop),"XY","#FFFFFF"))
            models.append(dict(type="cmu3DModel",id=uid,status="draft",label=f"Carved edge {state} {i}",
                               sourcePrototypes=[] if i else [proto],referencePrototype=proto,referenceRsi=RSI,
                               referenceState=state,sourceDirections=8,referenceDirection=i,directionalModels=ids,
                               sourcePinnedFacing=True,parts=parts))
            refs[uid]=np.asarray(img).reshape(-1,4)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(surfaces,sort_keys=False).encode(),check)
    emit(DIR/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    y,x=np.indices((32,32))
    xy=np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    for model in bm.load_models(MODELS):
        uid=model["id"]
        path=GLB_STAGE/(uid+".glb")
        emit(path,bm.glb_bytes(model),check)
        roots,trace=placed_meshes(path,standalone=True)
        depth,rgba=trace(roots[None],xy)
        ref=refs[uid]
        hit=np.isfinite(depth)
        assert np.array_equal(hit,ref[:,3]>0) and np.array_equal(rgba[hit],ref[hit]),uid
    print(len(models),len(surfaces),sum(len(m["parts"]) for m in models))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
