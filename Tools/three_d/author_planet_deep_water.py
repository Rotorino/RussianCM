"""Build planetary river and deep-water entities using their source-owned animation."""
import argparse
import json
import re
from copy import deepcopy

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit

RSI = "_RMC14/Tiles/planet/desert_water.rsi"
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetDeepWater"
OUTPUT = bm.WORLD_SOURCE / "planet_deep_water.yml"
EXISTING_FRAME = "CMU3DWaterArtRMCEntityDesertWaterDeep"
WATERS = (
    ("CMUOverlayWater", "Surface water overlay", .014, .018),
    ("CMUEntityShepDesertWaterDeep", "Shepherd deep river", .008, .012),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    families = (
        (RSI, "deep", EXISTING_FRAME, [4094, 4095], WATERS),
        ("_RMC14/Tiles/planet/sorokyne/sorokyne_water.rsi", "seashallow", None, [4086, 4087, 4088],
         (("RMCRiverSorokyne", "Sorokyne river", .008, .012),)),
        ("_RMC14/Tiles/planet/water.rsi", "seashallow", "CMU3DWaterArtCMFloorShallowWaterEntity", [4089, 4090],
         (("RMCFloorShallowWaterEntityRed", "Red shallow water", .008, .012),
          ("RMCFloorShallowWaterEntityDarkRed", "Dark red shallow water", .008, .012))),
    )
    reserved = {slot for _, _, _, slots, _ in families for slot in slots}
    for path in bm.WORLD_SOURCE.glob("*.yml"):
        if path != OUTPUT:
            used = {int(i) for i in re.findall(rb"(?m)^  atlasIndex: (\d+)", path.read_bytes())}
            assert not reserved.intersection(used), path

    models, surfaces, credits = [], [], []
    for rsi, name, existing, slots, waters in families:
        folder = bm.ROOT / "Resources/Textures" / rsi
        metadata = json.loads((folder / "meta.json").read_text())
        state = next(row for row in metadata["states"] if row["name"] == name)
        assert state.get("directions", 1) == 1 and state["delays"] == [[.3, .3, .3]]
        sheet = Image.open(folder / (name + ".png")).convert("RGBA")
        ids, available = [], iter(slots)
        for index in range(3):
            columns = sheet.width // 32
            x, y = index % columns * 32, index // columns * 32
            frame = sheet.crop((x, y, x+32, y+32))
            if index == 0 and existing:
                original = RESOURCES / "Textures/CMU14/ThreeD/Water" / (existing + ".png")
                assert Image.open(original).convert("RGBA").tobytes() == frame.tobytes()
                ids.append(existing)
                continue
            slot = next(available)
            uid = f"CMU3DPlanetDeepWaterFrame{index+1}" if rsi == RSI else f"CMU3DPlanetRiverFrame{slot}"
            ids.append(uid)
            file = TEXTURES / (uid + ".png")
            emit(file, bm.surfaces.png_bytes(frame), args.check)
            surfaces.append(dict(type="cmu3DSurface", id=uid, atlasIndex=slot,
                                 texture="/" + file.relative_to(RESOURCES).as_posix()))
        for prototype, label, bottom, top in waters:
            frames = [dict(parts=[dict(label="water surface", min=f"-0.5, -0.5, {bottom}",
                                       max=f"0.5, 0.5, {top}", color="#FFFFFF", surface=uid, surfaceAxis="XY")])
                      for uid in ids]
            tint = {"RMCRiverSorokyne":"#FFFFFF", "RMCFloorShallowWaterEntityRed":"#995555",
                    "RMCFloorShallowWaterEntityDarkRed":"#990000"}.get(prototype, "#FFFFFF33")
            model = dict(type="cmu3DModel", id="CMU3DPlanet" + prototype.removeprefix("CMU"), label=label,
                         status="draft", sourcePrototypes=[prototype], referencePrototype=prototype,
                         referenceRsi=rsi, referenceState=name, referenceTint=tint,
                         sourceDirections=1, sourceSpriteOffset="0,0", sourceSpriteRotates=True,
                         useEntityRotation=True, parts=deepcopy(frames[0]["parts"]),
                         spriteStates={name: dict(frames=frames, delays=state["delays"][0])},
                         description="Three original wave frames on a shallow horizontal surface. The source sprite "
                                     "owns the current frame, rotation and tint. Heights are inferred.")
            models.append(model)
        credits.append(f"{rsi}, {name} (three original frame crops)\n{metadata['license']}\n{metadata['copyright']}")
    emit(OUTPUT, yaml.safe_dump(models+surfaces, sort_keys=False, width=110).encode(), args.check)
    for model in models:
        checked = bm.validate_model(model)
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(checked), args.check)
    credit = "\n\n".join(credits) + "\nWater surfaces use inferred elevations. The live sprite supplies tint.\n"
    emit(TEXTURES / "LICENSE.txt", credit.encode(), args.check)
    print(f"{len(models)} water models, three source frames each, 900 ms cycles.")


if __name__ == "__main__":
    main()
