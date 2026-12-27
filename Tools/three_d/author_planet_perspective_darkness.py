"""Generate the uniform Banerjee darkness paint from its original effect and stair treads."""
import json
from pathlib import Path
import yaml
from PIL import Image
import build_models as bm
from author_planet_terrain_flora import emit, vec

RSI = "_RMC14/Structures/darkness.rsi"
SOURCE = "RMCPerspectiveDarkness"
MODEL = "CMU3DPlanetPerspectiveDarkness"
STAIR = "CMU3DInheritedStructureRMCAlmayerStairsCloud"


def models():
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    image = Image.open(folder/"darkness.png").convert("RGBA")
    assert image.size == (32,32) and image.getcolors() == [(1024,(0,0,0,191))]
    credit = f"{meta['copyright']} ({meta['license']})."
    def shade(label, low, high):
        z = high[2]
        return dict(label=label, min=vec((*low[:2],z+.002)), max=vec((*high[:2],z+.004)),
                    color="#000000BF",singleSided=True)
    base = dict(type="cmu3DModel",id=MODEL,label="Perspective darkness",status="draft",
                sourcePrototypes=[SOURCE],referencePrototype=SOURCE,referenceRsi=RSI,
                referenceState="darkness",sourceDirections=1,placement="floor",
                useEntityRotation=True,description=f"{credit} Uniform source alpha. Thin overlay follows the supporting surface.",
                parts=[shade("Floor shade",(-.5,-.5,0),(.5,.5,0))])
    yield base
    file = bm.WORLD_SOURCE/"garrison_inherited_structure_cloud.yml"
    stair = next(m for m in yaml.load(file.read_bytes(),Loader=yaml.CSafeLoader) if m["id"]==STAIR)
    treads = []
    for part in stair["parts"]:
        if part["label"].startswith("load bearing tread "):
            lo,hi = [tuple(map(float,part[key].split(","))) for key in ("min","max")]
            treads.append(shade("Shade on "+part["label"],lo,hi))
    assert len(treads)==4
    yield dict(base,id=MODEL+"Stairs",label="Perspective darkness on Almayer stairs",
               sourcePrototypes=[],parts=treads)


def main(check):
    file = bm.WORLD_SOURCE/"planet_perspective_darkness.yml"
    emit(file,yaml.safe_dump(list(models()),sort_keys=False).encode(),check)
    for model in bm.load_models(file):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
