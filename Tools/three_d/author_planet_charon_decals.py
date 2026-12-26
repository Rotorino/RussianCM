"""Charon's Crucible floor decals. Share the Hunter east frame without its placed offset."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

WORLD = bm.WORLD_SOURCE / "planet_charon_decals.yml"
ART = WORLD.with_name("planet_charon_decals_art.yml")
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonDecals"
GRIME = "CMUHunterShipObjEffectDecalStrataDecalsGrimeGrime3Grime3East"
BEE = "RMCHefaDecalBee"
EAST = "CMU3DPlanetEnvironmentalSurface33601"
BEE_ART = "CMU3DPlanetCharonDecalSurface26724"
RSI = "_RMC14/Structures/hefa_decals.rsi"
STRATA = "CMU14/HunterShip/effects/strata_decals.rsi"


def run(check):
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    assert 26724 not in used
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert {"name": "bee"} in meta["states"]
    bee = Image.open(folder/"bee.png").convert("RGBA")
    assert bee.size == (32,32)
    frame = Image.open(bm.resource_file(STRATA)/"grime3.png").convert("RGBA").crop((0,32,32,64))
    shared = RESOURCES / "Textures/CMU14/ThreeD/PlanetEnvironmentProps" / (EAST+".png")
    assert Image.open(shared).convert("RGBA").tobytes() == frame.tobytes()
    file = FOLDER / (BEE_ART+".png")
    emit(file,bm.surfaces.png_bytes(bee),check)
    art = [dict(type="cmu3DSurface",id=BEE_ART,atlasIndex=26724,texture="/"+file.relative_to(RESOURCES).as_posix())]
    models = []
    for uid,rsi,state,artwork,direction,count,z in [
        (GRIME,STRATA,"grime3",EAST,2,4,.014),
        (BEE,RSI,"bee",BEE_ART,0,1,.012),
    ]:
        # The east grime overlaps the earlier dirt_2 at the same center. Give
        # the later layer its own elevation in both portable mesh layouts.
        part = patch("ground decal",(-.5,-.5,z-.001),(.5,.5,z),artwork,"XY","#FFFFFF")
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+uid,label="Charon "+state,status="draft",
                           sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,referenceState=state,
                           referenceDirection=direction,sourceDirections=count,referenceTint="#FFFFFF",parts=[part]))
        if uid == GRIME:
            models[-1]["sourcePinnedFacing"] = True
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(WORLD,yaml.safe_dump(models,sort_keys=False).encode(),check)
    note = f"{RSI} (bee)\n{meta['license']}\n{meta['copyright']}\n"
    emit(FOLDER/"LICENSE.txt",note.encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(bm.validate_model(model)),check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    run(parser.parse_args().check)
