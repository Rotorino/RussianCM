"""Author the mapped single-piece gold and silver ores from the stock material RSI."""
import argparse
import json

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, emit, vec
from planet_placed_glb_check import placed_meshes


RSI = "Objects/Materials/ore.rsi"
MODELS = bm.WORLD_SOURCE/"planet_loose_ore.yml"


def model(state, image):
    mask = image[:,:,3] == 255
    assert np.array_equal(mask,image[:,:,3]>0) and not np.any(mask[[0,-1]]) and not np.any(mask[:,[0,-1]])
    # Build a raised core within each lobe and retain the source's exposed
    # mineral seams. The contour steps down to the deck on every side.
    depth = np.zeros(mask.shape,dtype=int)
    inside = mask.copy()
    while inside.any():
        depth += inside
        inside = np.logical_and.reduce([inside,np.roll(inside,1,0),np.roll(inside,-1,0),
                                        np.roll(inside,1,1),np.roll(inside,-1,1)])
    height = np.where(mask, .012+.022*depth+image[:,:,:3].max(axis=2)*.00007, 0)
    parts = []
    for row in range(32):
        start = 0
        while start < 32:
            end = start+1
            while end<32 and height[row,end]==height[row,start] and np.array_equal(image[row,end],image[row,start]):
                end += 1
            if mask[row,start]:
                rgb = image[row,start,:3]
                parts.append(dict(label="Ore face",min=vec((start/32-.5,.5-(row+1)/32,0)),
                                  max=vec((end/32-.5,.5-row/32,height[row,start])),
                                  color="#"+rgb.tobytes().hex().upper()))
            start = end
    prototype = state.title()+"Ore1"
    return dict(type="cmu3DModel",id="CMU3DPlanet"+prototype,label=state.title()+" ore",status="draft",
                sourcePrototypes=[prototype],referencePrototype=prototype,referenceRsi=RSI,referenceState=state,
                sourceSpriteOffset="0,0",sourceDirections=1,sourceSpriteRotates=True,useEntityRotation=True,
                placement="surface",parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1.])})


def main(check):
    folder = bm.resource_file(RSI)
    images = {state:np.asarray(Image.open(folder/(state+".png")).convert("RGBA")) for state in ("gold","silver")}
    meta = json.loads((folder/"meta.json").read_bytes())
    assert all(dict(name=state) in meta["states"] for state in images)
    emit(MODELS,yaml.safe_dump([model(state,image) for state,image in images.items()],sort_keys=False).encode(),check)
    emit(RESOURCES/"Textures/CMU14/ThreeD/PlanetLooseOre/LICENSE.txt",
         f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    y,x = np.indices((32,32))
    samples = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    for ore in bm.load_models(MODELS):
        name = ore["id"]+".glb"
        emit(bm.OUTPUT/name,bm.glb_bytes(ore),check)
        if check:
            roots,trace = placed_meshes(GLB_STAGE/name,standalone=True)
            heights,paint = trace(roots[None],samples,highest=True,srgb_factors=True)
            source = images[ore["referenceState"]].reshape(-1,4)
            assert np.array_equal(paint,source) and np.array_equal(np.isfinite(heights),source[:,3]>0)
            print(name,len(ore["parts"]),"parts;",np.isfinite(heights).sum(),"source pixels")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
