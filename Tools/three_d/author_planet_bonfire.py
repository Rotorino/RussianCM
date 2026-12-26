"""Build the burning log pile used on Port Nereid and legacy LV-624."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, emit, patch
from planet_placed_glb_check import placed_meshes

MODELS = bm.WORLD_SOURCE/"planet_bonfire.yml"
ART = MODELS.with_name("planet_bonfire_art.yml")
TEXTURES = RESOURCES/"Textures/CMU14/ThreeD/PlanetBonfire"
RSI = "Structures/Decoration/bonfire.rsi"


def main(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    state = next(s for s in meta["states"] if s["name"]=="burning")
    delays, = state["delays"]
    base = np.asarray(Image.open(folder/"bonfire.png").convert("RGBA"))
    sheet = Image.open(folder/"burning.png").convert("RGBA")
    used = {int(slot) for p in bm.SOURCE.rglob("*.yml") if p!=ART
            for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",p.read_bytes())}
    art, skins, poses, frames = [],{},[],[]

    def surface(strip):
        data = bm.surfaces.png_bytes(Image.fromarray(strip))
        if data not in skins:
            slot = 36100+len(art)
            assert slot not in used and slot<=36863
            uid = f"CMU3DPlanetBonfireSurface{slot}"
            file = TEXTURES/(uid+".png")
            emit(file,data,check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            skins[data] = uid
        return skins[data]

    for i in range(len(delays)):
        l,t = 32*(i%(sheet.width//32)),32*(i//(sheet.width//32))
        frame = np.asarray(sheet.crop((l,t,l+32,t+32)))
        frames.append(frame)
        parts = []
        for x in range(32):
            rows = np.where(base[:,x,3]>0)[0]
            top,bottom = int(rows.min()),int(rows.max())+1
            height = min(6,2+min(x,31-x))
            seam = bottom-height
            # Keep the rim and illuminated logs in place throughout the loop.
            # Changed flame colours rise above the bed. The cooler colours
            # that the RSI paints into the timber stay on its visible surface.
            burning = (frame[:,x,3]>0)&(np.any(frame[:,x]!=base[:,x],axis=1))
            flame = burning & ((frame[:,x,0]==255)|(base[:,x,3]==0)) & (np.arange(32)<seam)
            wood = np.where(flame[:,None],base[:,x],frame[:,x])[:,None,:]
            x0,x1 = (x-16)/32,(x-15)/32
            front,back = (16-bottom)/32,(16-top-height)/32
            parts.append(patch("Split log crown",(x0,front,height/32-1/1024),(x1,back,height/32),
                               surface(wood[top:seam]),"XY","#FFFFFF"))
            parts.append(patch("Charred wood and ash",(x0,front,0),(x1,back,height/32-1/1024),
                               surface(wood[seam:bottom]),"XZ","#FFFFFF"))
            if flame.any():
                fire_y = np.where(flame)[0]
                a,b = int(fire_y.min()),int(fire_y.max())+1
                strip = np.where(flame[:,None],frame[:,x],0)[a:b,None,:]
                y = (16-b-height-.05)/32
                z = (height+.05)/32
                # Retain one half-size unit after first-person quantization.
                parts.append(patch("Flame tongue",(x0,y,z),(x1,y+1/1024,z+(b-a)/32),
                                   surface(strip),"XZ","#FFFFFF"))
        poses.append(dict(parts=parts))
    model = dict(type="cmu3DModel",id="CMU3DPlanetBonfire",label="Bonfire",status="draft",sourcePrototypes=["Bonfire"],
                 referencePrototype="Bonfire",referenceRsi=RSI,referenceState="burning",sourceDirections=1,
                 sourceSpriteOffset="0,0",sourceSpriteRotates=False,parts=deepcopy(poses[0]["parts"]),
                 spriteStates={"burning":dict(frames=poses,delays=delays)})
    emit(MODELS,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    built, = bm.load_models(MODELS)
    path = GLB_STAGE/(model["id"]+".glb")
    emit(path,bm.glb_bytes(built),check)
    y,x = np.mgrid[:32,:32]
    rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    for i,frame in enumerate(frames):
        roots,trace = placed_meshes(path,standalone=True,animation="burning",seconds=sum(delays[:i])+.001)
        h,actual = trace(roots[None],rays,oblique=True)
        source = frame.reshape(-1,4)
        painted = source[:,3]>0
        assert np.array_equal(np.isfinite(h),painted) and np.array_equal(actual[painted],source[painted]),i
    print(f"{len(frames)} bonfire frames, {len(art)} surfaces, {len(frames)*1024} matched source samples.")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
