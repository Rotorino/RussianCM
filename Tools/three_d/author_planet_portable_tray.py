"""Match the portable hydroponics tray and retain the five independent live alert strips."""

import argparse

import json

import re



from PIL import Image

import yaml



import build_models as bm

from author_planet_terrain_flora import RESOURCES, emit, patch



MODEL = "CMU3DPlanetPortableTray"

SOURCE = bm.WORLD_SOURCE / "planet_portable_tray.yml"

ART = bm.WORLD_SOURCE / "planet_portable_tray_art.yml"

FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetPortableTray"

RSI = "Structures/Hydroponics/containers.rsi"

OVERLAYS = "Structures/Hydroponics/overlays.rsi"

BASE = "hydrotray3"

ALERTS = ("harvest3", "lowhealth3", "alert3", "lownutri3", "lowwater3")

PATCHES = (

    ("rear rail", (3,18,29,19), .385),

    ("back lip", (2,19,30,21), .385),

    ("west rim", (1,21,3,24), .385),

    ("water bed", (3,21,29,24), .334),

    ("east rim", (29,21,31,24), .385),

    ("front lip", (1,24,31,25), .385),

    ("monitor rail", (2,25,30,27), .385),

    ("control strip", (1,27,31,28), .385),

    ("wide stand", (0,28,32,30), .18),

    ("foot", (2,30,30,31), .18),

)





def generate(check):

    folder = bm.resource_file(RSI)

    meta = json.loads((folder / "meta.json").read_bytes())

    states = {s["name"]:s for s in meta["states"]}

    frame = Image.open(folder / (BASE+".png")).convert("RGBA")

    assert states[BASE] == {"name":BASE} and frame.size == (32,32)

    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART

                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}

    surfaces, images, parts = [], {}, []



    def register(image):

        assert image.getchannel("A").getextrema() == (255,255)

        key = image.size, image.tobytes()

        if key not in images:

            slot = 26739 + len(images)

            if slot > 26782 or slot in occupied:

                raise ValueError(f"Unavailable terrain surface {slot}")

            name = f"CMU3DPlanetPortableTraySurface{slot}"

            file = FOLDER/(name+".png")

            images[key] = name

            emit(file, bm.surfaces.png_bytes(image), check)

            surfaces.append(dict(type="cmu3DSurface", id=name, atlasIndex=slot,

                                 texture="/"+file.relative_to(RESOURCES).as_posix()))

        return images[key]



    covered = Image.new("RGBA", (32,32))

    for label, rect, height in PATCHES:

        left, top, right, bottom = rect

        image = frame.crop(rect)

        assert covered.crop(rect).getbbox() is None

        covered.paste(image,(left,top))

        parts.append(patch(label, (left/32-.5,.5-bottom/32,0), (right/32-.5,.5-top/32,height),

                           register(image), "XY", "#FFFFFF"))

    assert frame.getchannel("A").tobytes() == covered.getchannel("A").tobytes()

    # Alerts are independent live layers. Never add their first frames to the saved base pose.

    folder = bm.resource_file(OVERLAYS)

    overlay_meta = json.loads((folder / "meta.json").read_bytes())

    states = {s["name"]:s for s in overlay_meta["states"]}

    alerts = {}

    for index, state in enumerate(ALERTS):

        assert states[state]["delays"] == [[.1]*7]

        sheet = Image.open(folder/(state+".png")).convert("RGBA")

        assert sheet.size == (96,96)

        alerts[state] = []

        for step in range(7):

            x, y = step%3*32, step//3*32

            tile = sheet.crop((x,y,x+32,y+32))

            left = 4 + 5*index

            assert tile.getbbox() == (left,27,left+4,30)

            alerts[state].append(register(tile.crop(tile.getbbox())))



    model = dict(type="cmu3DModel", id=MODEL, label="Portable hydroponics tray", status="draft",

                 sourcePrototypes=["CMUHydroponicsTrayPortable", "hydroponicsTray"], sourceDirections=1,

                 referencePrototype="CMUHydroponicsTrayPortable", referenceRsi=RSI, referenceState=BASE,

                 parts=parts, supportSurfaces=[p["label"] for p in parts[:-2]],

                 description="Portable hydrotray3 with inferred heights. Alerts and crops use runtime state.")

    emit(SOURCE, yaml.safe_dump([model], sort_keys=False).encode(), check)

    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)

    credit = "".join(f"{path} ({data['license']})\n{data['copyright']}\n"

                     for path, data in ((RSI, meta), (OVERLAYS, overlay_meta)))

    emit(FOLDER/"LICENSE.txt", credit.encode(), check)

    bm.surfaces.load_surfaces.cache_clear()

    emit(bm.OUTPUT/(MODEL+".glb"), bm.glb_bytes(bm.validate_model(model)), check)

    return alerts





if __name__ == "__main__":

    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--check", action="store_true")

    generate(parser.parse_args().check)
