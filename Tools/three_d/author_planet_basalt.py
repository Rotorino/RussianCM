"""Build the connected basalt wall from the Charon's Crucible RSI."""
import argparse
import re
import yaml
import build_models as bm
from author_planet_terrain_flora import RESOURCES, Wall, make_wall, emit

PROTOTYPE = "CMUWallCharonsCrucibleRock"
RSI = "CMU14/Structures/CharonsCrucible/lava_walls.rsi"
ART = bm.WORLD_SOURCE / "planet_basalt_art.yml"
WORLD = bm.WORLD_SOURCE / "planet_basalt.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetBasalt"


def generate(check):
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    if occupied.intersection(range(26000,26033)):
        raise ValueError("Basalt surface allocation conflicts with the library")
    art = {}
    wall = Wall("CharonsBasalt","lava_walls","solaris_rock",26000,2.35,(PROTOTYPE,))
    model, credit = make_wall(wall,art,check,source_rsi=RSI,texture_dir=FOLDER)
    model.update(label="Charon's Crucible basalt",description="Connected basalt crown above a solid volcanic rock wall.")
    for path,rows in ((ART,list(art.values())),(WORLD,[model])):
        emit(path,yaml.safe_dump(rows,sort_keys=False,width=110).encode(),check)
    emit(FOLDER/"LICENSE.txt",(credit+"\n\nThe crown uses the eight four-direction source sheets. "
          "The inferred 2.35-tile side faces repeat mirrored courses of the isolated lower band. "
          "The solid core takes its color from the basalt. Derived textures and geometry retain CC-BY-SA-3.0.\n").encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(bm.validate_model(model)),check)
    print(len(art),"surfaces, 256 neighbor masks verified")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
