"""Recreate the CM13 ice colony tabletop figurine in the stock palette."""
import argparse
import json

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import emit, vec

RSI = "CMU14/Structures/CM13/ice_colony_props.rsi"
OWNER = "CMUPropHulaGirl"
MODEL = "CMU3DPlanetHulaFigurine"


def main(check):
    root = bm.resource_file(RSI)
    meta = json.loads((root/"meta.json").read_bytes())
    assert {"name":"hula_girl"} in meta["states"]
    rgba = Image.open(root/"hula_girl.png").convert("RGBA")
    assert rgba.size == (32,32) and rgba.getbbox() == (12,9,18,21)
    parts = []
    for y in range(9,21):
        for x in range(12,18):
            r,g,b,a = rgba.getpixel((x,y))
            if not a:
                continue
            assert a == 255
            name = ("Hair" if y==9 else "Head and garland" if y<12 else
                    "Bodice and arms" if y<15 else "Skirt" if y<17 else
                    "Legs" if y==17 else "Stand")
            # The plinth is five pixels south of center. The amber sill
            # ends 4.16 pixels south, leaving 0.84 px behind the front.
            # Keep the rear inside the projected silhouette, and vary the
            # front relief within half a source pixel.
            depth = .75 if rgba.getpixel((x,y-1))[3] else .375
            front = -.4375 if name in ("Stand", "Skirt", "Head and garland") else -.25
            parts.append(dict(label=name, min=vec(((x-16)/32,front/32,(20-y)/32)),
                              max=vec(((x-15)/32,depth/32,(21-y)/32)),
                              color="#"+bytes((r,g,b)).hex().upper()))
    assert len(parts) == 44
    model = dict(type="cmu3DModel",id=MODEL,label="Ice colony hula figurine",status="draft",
                 sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=RSI,
                 referenceState="hula_girl",placement="surface",groundOffset="0, -0.15625",
                 parts=parts,description=f"{meta['copyright']} ({meta['license']}). Original palette and silhouette. Inferred depth.")
    path = bm.WORLD_SOURCE/"planet_hula_figurine.yml"
    emit(path,yaml.safe_dump([model],sort_keys=False).encode(),check)
    verified, = bm.load_models(path)
    emit(bm.OUTPUT/(MODEL+".glb"),bm.glb_bytes(verified),check)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
