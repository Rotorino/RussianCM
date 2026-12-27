"""Fit the blue memorial bouquet over the adjoining loose USS Bush flower."""
import argparse
from copy import deepcopy
import json

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, emit, vec
from planet_placed_glb_check import placed_meshes


def memorial():
    model = next(m for m in yaml.safe_load((bm.WORLD_SOURCE/"garrison_decor_final_cloud.yml").read_bytes())
                 if m["id"] == "CMU3DCMMemorialMaintainersDecorFinalCloud")
    parts = []
    for part in model["parts"]:
        if part["label"] not in {"solid rear structural slab","bottom stepped continuous plinth"}:
            parts.append(part)
            continue
        # Set the back course in one source pixel behind the moulded ends.
        # The two courses meet along a full face. Every engraved front stays
        # in its original place and the slab still supports both edge trims.
        x,y,z = bm.vector(part["min"])
        right,back,top = bm.vector(part["max"])
        joint = back - 3/32
        parts.extend([{**part,"max":vec((right,joint,top))},
                      {**part,"label":part["label"]+" inset back","min":vec((x+1/32,joint,z)),
                       "max":vec((right-1/32,back,top))}])
    model.update(id="CMU3DPlanetMemorialFlowerEdge",label="Memorial with recessed rear moulding",
                 referencePrototype="CMMemorial",sourcePrototypes=[],parts=parts)
    return model


def main(check):
    original = next(m for m in yaml.safe_load((bm.WORLD_SOURCE/"planet_vases.yml").read_bytes())
                    if m["referencePrototype"] == "RMCFlowerVaseBlue")
    folder = bm.resource_file(original["referenceRsi"])
    state = original["referenceState"]
    image = np.asarray(Image.open(folder/(state+".png")).convert("RGBA"))
    meta = json.loads((folder/"meta.json").read_bytes())
    assert image.shape == (32,32,4) and {"name":state} in meta["states"]
    # The purple and white corollas occupy rows 2–9. Row 10 is the
    # turquoise rim with the two dark stem ends. Keep the upright vessel.
    assert tuple(image[10,15]) == (84,55,49,255)
    parts = [deepcopy(p) for p in original["parts"] if bm.vector(p["max"])[2] <= .375]
    assert len(parts) == 6
    # Seat the vessel closer to the stems. The ribbon lies to its south.
    for part in parts:
        for key in ("min","max"):
            x,y,z = bm.vector(part[key])
            part[key] = vec((x,y+7/32,z))

    def box(label, low, high, rgb):
        parts.append(dict(label=label,min=vec(low),max=vec(high),color="#"+bytes(rgb).hex().upper()))

    # The two cut stems rest on the rear lip and carry the inclined heads.
    # CMU14 - end stems at the underside of the lowest petal row.
    for x in (-1/64,1/64):
        # CMU14 prior: box("Cut stem", (x-.009,-.19+7/32,.356), (x+.009,.194,.378), image[10,15,:3])
        box("Cut stem", (x-.009,-.19+7/32,.356), (x+.009,.194,12/32), image[10,15,:3])
    for row in range(2,10):
        x = 0
        while x < 32:
            color = image[row,x]
            start = x
            x += 1
            while x < 32 and np.array_equal(color,image[row,x]):
                x += 1
            if color[3]:
                box("Rose petals", ((start-16)/32,(15-row)/32,(21-row)/32),
                    ((x-16)/32,(16-row)/32,(22-row)/32), color[:3])
        # Join consecutive stepped rows only inside their shared paint.
        # These narrow bridges sit behind the southern row in the front view
        # and below the northern surface in plan.
        if row < 9:
            both = (image[row,:,3] > 0) & (image[row+1,:,3] > 0)
            for start,end in zip(np.where(np.diff(np.r_[False,both].astype(int))==1)[0],
                                 np.where(np.diff(np.r_[both,False].astype(int))==-1)[0]+1):
                box("Petal fold", ((start-16)/32,(15-row)/32,(21-row)/32-.004),
                    # CMU14 - meet the upper petal underneath without a coplanar front face.
                    # CMU14 prior: ((end-16)/32,(15-row)/32+.003,(21-row)/32+.004), image[row,start,:3])
                    ((end-16)/32,(15-row)/32+.003,(21-row)/32), image[row,start,:3])
    original.update(id="CMU3DPlanetBlueVaseOverHorizonFlower",label="Blue vase with leaning bouquet",
                    sourcePrototypes=[],parts=parts,
                    spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))], delays=[1.])})
    file = bm.WORLD_SOURCE/"planet_flower_arrangements.yml"
    monument = memorial()
    emit(file,yaml.safe_dump([original,monument],sort_keys=False).encode(),check)
    emit(RESOURCES/"Textures/CMU14/ThreeD/PlanetCutFlowers/LICENSE-blue-vase.txt",
         f"{original['referenceRsi']} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    memorial_meta = json.loads((bm.resource_file(monument["referenceRsi"])/"meta.json").read_bytes())
    emit(RESOURCES/"Textures/CMU14/ThreeD/PlanetCutFlowers/LICENSE-memorial.txt",
         f"{monument['referenceRsi']} ({memorial_meta['license']})\n{memorial_meta['copyright']}\n".encode(),check)
    for model in bm.load_models(file):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
        print(model["id"],len(model["parts"]),"parts")
    if check:
        roots,trace = placed_meshes(GLB_STAGE/(original["id"]+".glb"),standalone=True)
        row,column = np.indices(image.shape[:2]).reshape(2,-1)
        for front in (False,True):
            mask = np.ones_like(row,dtype=bool) if front else row < 10
            vertical = 21.5-row if front else row-15.5
            samples = np.column_stack(((column[mask]-15.5)/32,vertical[mask]/32))
            _,paint = trace(roots[None],samples,front=front,highest=True,srgb_factors=True)
            assert np.array_equal(paint,image[row[mask],column[mask]]), ("front" if front else "crown")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
