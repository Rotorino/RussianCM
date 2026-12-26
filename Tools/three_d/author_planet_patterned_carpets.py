"""Bind the original blue and pink CM carpet sections with their saved rotations."""
import argparse
import json
import re

import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import emit, patch

MODELS=bm.WORLD_SOURCE/"planet_patterned_carpets.yml"
ART=MODELS.with_name("planet_patterned_carpets_art.yml")


def main(check):
    sources=[path.read_bytes() for path in bm.WORLD_SOURCE.rglob("*.yml") if path not in (MODELS,ART)]
    slots={int(s) for raw in sources for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    models,art=[],[]
    for color in ("Blue","Pink"):
        rsi=f"_RMC14/Structures/Furniture/Carpets/{color.lower()}_carpet.rsi"
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/"meta.json").read_bytes())
        assert meta["license"]=="CC-BY-SA-3.0" and meta["copyright"]
        for section in range(1,10):
            proto=f"RMCCarpet{color}{section}"
            assert not any(re.search(rb"(?m)^  - "+proto.encode()+rb"\r?$",raw) for raw in sources)
            state=f"bcarpet{section:02d}"
            assert {"name":state} in meta["states"]
            with Image.open(folder/(state+".png")) as tex:
                assert tex.size==(32,32) and tex.convert("RGBA").getchannel("A").getextrema()==(255,255)
            sid=f"CMU3DPlanet{color}CarpetFabric{section}"
            slot=34300+len(art)
            assert slot not in slots
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture=f"/Textures/{rsi}/{state}.png"))
            models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label=f"{color} woven carpet section {section}",
                               status="draft",sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,
                               referenceState=state,sourceDirections=1,useEntityRotation=True,
                               parts=[patch("Woven carpet",(-.5,-.5,.002),(.5,.5,.014),sid,"XY","#FFFFFF")]))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    attribution="# Original source artwork and CC-BY-SA-3.0 attribution are retained in each referenced RSI's meta.json.\n"
    emit(ART,(attribution+yaml.safe_dump(art,sort_keys=False)).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in bm.load_models(MODELS):
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(m),check)
    print(len(models),"exact patterned carpet sections")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
