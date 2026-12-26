"""Match the fixed hydroponics tray and retain the five independent live alert strips."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODEL = "CMU3DHydroponicsTray"
SOURCE = bm.WORLD_SOURCE / "garrison_interiors.yml"
ART = bm.WORLD_SOURCE / "planet_hydro_tray_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetHydroTray"
RSI = "_RMC14/Structures/hydroponics.rsi"
BASE = "hydrotray3"
ALERTS = ("over_harvest3", "over_lowhealth3", "over_alert3", "over_lownutri3", "over_lowwater3")
PATCHES = (
    ("rear rail", (2,18,30,19), .385),
    ("silver back lip", (1,19,31,20), .385),
    ("west rim", (1,20,3,24), .385),
    ("water bed", (3,20,29,24), .334),
    ("east rim", (29,20,31,24), .385),
    ("silver front lip", (1,24,31,26), .385),
    ("monitor rail", (2,26,30,28), .385),
    ("lower stand", (1,28,31,31), .18),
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
            slot = 36825 + len(images)
            if slot > 36863 or slot in occupied:
                raise ValueError(f"Unavailable terrain surface {slot}")
            name = f"CMU3DPlanetHydroTraySurface{slot}"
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

    source = SOURCE.read_text(encoding="utf-8")
    start = source.index("- type: cmu3DModel\n  id: "+MODEL+"\n")
    end = source.index("\n- type:", start)
    model, = yaml.safe_load(source[start:end])
    assert model["sourcePrototypes"] == ["CMHydroponicsTray"]
    model.pop("supportSurface", None)
    model.update(referencePrototype="CMHydroponicsTray", referenceRsi=RSI, referenceState=BASE, parts=parts,
                 supportSurfaces=[p["label"] for p in parts[:-1]],
                 description="Stationary hydrotray3 base with recessed water bed. Heights are inferred. Alerts and crops use runtime state.")
    emit(SOURCE, (source[:start]+yaml.safe_dump([model], sort_keys=False).rstrip()+source[end:]).encode(), check)
    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)
    emit(FOLDER/"LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(bm.OUTPUT/(MODEL+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    return alerts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
