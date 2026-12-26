"""Build the loose bronze medal crossing the USS Bush horizon flower."""
import argparse
from copy import deepcopy
import json

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, vec


def main(check):
    prototype = "RMCMedalBronzeService"
    rsi = "_RMC14/Objects/Medals/bronze.rsi"
    folder = bm.resource_file(rsi)
    meta = json.loads((folder / "meta.json").read_bytes())
    assert {"name": "icon"} in meta["states"]
    image = np.asarray(Image.open(folder / "icon.png").convert("RGBA"))
    assert image.shape == (32,32,4) and set(np.unique(image[:,:,3])) == {0,255}
    y = np.indices(image.shape[:2])[0]
    ink = image[:,:,3] > 0
    parts = []
    # The original depicts a striped ribbon, a narrow suspension loop and
    # a struck pendant. Use its individual shades for the raised relief.
    for name, shape, base, relief in (
        ("Folded ribbon", y < 12, .047, .024),
        ("Suspension loop", (12 <= y) & (y < 15), .034, 0),
        ("Struck bronze", y >= 15, .037, .022),
    ):
        for color in np.unique(image[shape & ink,:3], axis=0):
            pixels = shape & ink & np.all(image[:,:,:3] == color, axis=2)
            height = base + relief * float(color.max())/255
            for (l,t,r,b),_ in rectangles(pixels):
                parts.append(dict(label=name,min=vec((l/32-.5,.5-b/32,0)),
                                  max=vec((r/32-.5,.5-t/32,height)),
                                  color="#" + bytes(color).hex().upper()))
    model = dict(type="cmu3DModel",id="CMU3DPlanet"+prototype,label="Bronze service medal",
                 status="draft",referencePrototype=prototype,sourcePrototypes=[prototype],
                 referenceRsi=rsi,referenceState="icon",sourceDirections=1,placement="surface",
                 sourceSpriteRotates=True,useEntityRotation=True,sourceSpriteOffset="0,0",parts=parts,
                 spriteStates={"icon": dict(frames=[dict(parts=deepcopy(parts))], delays=[1.])})
    file = bm.WORLD_SOURCE / "planet_flower_medal.yml"
    emit(file,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(RESOURCES / "Textures/CMU14/ThreeD/PlanetCutFlowers/LICENSE-medal.txt",
         f"{rsi} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    compiled, = bm.load_models(file)
    emit(bm.OUTPUT / (model["id"] + ".glb"),bm.glb_bytes(compiled),check)
    print(f"{prototype}: {len(parts)} solids from {ink.sum()} opaque source texels")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
