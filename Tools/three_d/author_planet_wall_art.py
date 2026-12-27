"""Rebuild the saved Banerjee graffiti and Hybrisa pilot artwork at its saved pixel scale."""
import argparse
import json
import re

from PIL import Image, ImageChops
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch



RSI = "_RMC14/Structures/hybrisa_props_decals.rsi"
STATES = {
    "RMCWallPropGraffitiTwo": "zgraffiti2",
    "RMCWallPropGraffitiThree": "zgraffiti3",
    "RMCWallPropGraffitiFour": "zgraffiti4",
    "RMCWallPropGraffitiFive": "zgraffiti5",
    "RMCWallPropGraffitiSeven": "zgraffiti7",
    "RMCWallPropDeadPilot": "pilotbody_decap1",
}
OUTPUT = bm.WORLD_SOURCE / "planet_wall_art.yml"
ART = OUTPUT.with_name("planet_wall_art_surfaces.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetWallArt"


def main(check):
    occupied = {int(i) for path in bm.WORLD_SOURCE.glob("*.yml") if path != ART
                for i in re.findall(rb"(?m)^  atlasIndex: (\d+)", path.read_bytes())}
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_text(encoding="utf8"))
    width, height = meta["size"]["x"], meta["size"]["y"]
    models, art, surfaces = [], [], {}
    for prototype, state in STATES.items():
        definition = next(row for row in meta["states"] if row["name"] == state)
        directions = definition.get("directions", 1)
        assert directions == 1 and "delays" not in definition
        sheet = Image.open(folder / (state + ".png")).convert("RGBA")
        assert sheet.size == (64, 96)
        uid = "CMU3DPlanet" + prototype
        frame = sheet
        reconstructed = Image.new("RGBA", frame.size)
        parts = []
        # Keep each atlas patch within 32 texels and retain the original 64x96 pivot.
        for y in range(0, height, 32):
            for x in range(0, width, 32):
                block = frame.crop((x, y, x + 32, y + 32))
                if not block.getchannel("A").getbbox():
                    continue
                key = block.tobytes()
                if key not in surfaces:
                    index = 26725 + len(art)
                    assert index not in occupied and index < 26755
                    surface = f"CMU3DPlanetWallArtSurface{index}"
                    path = TEXTURES / (surface + ".png")
                    emit(path, bm.surfaces.png_bytes(block), check)
                    art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=index,
                                    texture="/" + path.relative_to(RESOURCES).as_posix()))
                    surfaces[key] = surface
                reconstructed.paste(block, (x, y))
                parts.append(patch("wall artwork", ((x-width/2)/32, (height/2-y-32)/32, .011),
                                   ((x+32-width/2)/32, (height/2-y)/32, .012), surfaces[key], "XY", "#FFFFFF"))
        assert not ImageChops.difference(frame.convert("RGBa"), reconstructed.convert("RGBa")).getbbox(alpha_only=False)
        model = dict(type="cmu3DModel", id=uid, label=prototype, status="draft",
                     sourcePrototypes=[prototype], referencePrototype=prototype,
                     referenceRsi=RSI, referenceState=state, referenceDirection=0,
                     sourceDirections=directions, parts=parts)
        models.append(model)
    for path, rows in ((ART, art), (OUTPUT, models)):
        emit(path, yaml.safe_dump(rows, sort_keys=False).encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    emit(TEXTURES / "LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    print(f"{len(models)} source frames reconstructed, {len(art)} unique atlas patches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
