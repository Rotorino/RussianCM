"""Charon research samples and their shared steel trays."""
import argparse
import json

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import emit, vec

SOURCE = bm.WORLD_SOURCE / "planet_research_samples.yml"
SUBJECTS = {"CMUKitchenTray": "Pressed steel tray", "CMUWeedExtract": "Weed extract",
            "CMUSampleJar": "Research sample jar"}


def sections(proto, pixels):
    mask = pixels[:,:,3] > 0
    y,x = np.indices(mask.shape)
    if proto == "CMUKitchenTray":
        # A rolled outer edge, stamped shoulder and low central well.
        rim = np.minimum.reduce([x-2,29-x,y-14,27-y])
        levels = np.select([rim==0,rim==1,rim==2], [4,5,3], default=2)
    elif proto == "CMUSampleJar":
        # Profile of the screw lid, glass shoulders and rounded lower edge.
        # Keep one colored column per painted area so glass opacity is applied once.
        edge = np.minimum(x-10,21-x)
        profile = np.array([6,12,16,19,21,22])[edge.clip(0,5)]
        levels = np.where(y<18,profile+2,profile)
        levels = np.where((y==9)|(y==24),levels-3,levels)
    else:
        # Curved fragment with a raised central ridge, one step per inner ring.
        levels = mask.astype(int)
        inner = mask
        for _ in range(2):
            inner = np.logical_and.reduce([inner,np.roll(inner,1,0),np.roll(inner,-1,0),
                                           np.roll(inner,1,1),np.roll(inner,-1,1)])
            levels += inner
        levels *= 3
    for row,col in zip(*np.nonzero(mask)):
        if not mask[row,col]:
            continue
        same = mask & (levels == levels[row,col]) & np.all(pixels==pixels[row,col],axis=2)
        l,t = int(col),int(row)
        r,b = l+1,t+1
        while r<32 and same[t,r]:
            r += 1
        while b<32 and np.all(same[b,l:r]):
            b += 1
        mask[t:b,l:r] = False
        color = pixels[t,l]
        part = dict(label=f"Section {l},{t}",min=vec((l/32-.5,.5-b/32,0)),
                    max=vec((r/32-.5,.5-t/32,levels[t,l]/128)),
                    color="#"+color[:3].tobytes().hex().upper())
        if color[3] < 255:
            part.update(singleSided=True,color="#"+color.tobytes().hex().upper())
        yield part


def generate(check):
    models = []
    for proto,label in SUBJECTS.items():
        rsi = f"CMU14/Objects/CM13/{proto}.rsi"
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/"meta.json").read_bytes())
        assert meta["states"] == [{"name":"icon"}]
        image = np.asarray(Image.open(folder/"icon.png").convert("RGBA"))
        assert image.shape == (32,32,4)
        parts = list(sections(proto,image))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+proto[3:],label=label,status="draft",
                           sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,
                           referenceState="icon",sourceDirections=1,placement="surface",useEntityRotation=True,
                           description=f"Original palette and silhouette from {rsi} ({meta['license']}). {meta['copyright']}",
                           parts=parts))
    emit(SOURCE,yaml.safe_dump(models,sort_keys=False).encode(),check)
    for m in bm.load_models(SOURCE):
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(m),check)
        print(m["id"],len(m["parts"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
