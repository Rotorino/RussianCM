"""Rebuild low grass with source-aligned roots, shadow and tapered tufts."""
import argparse
import json

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import ART, RESOURCES, emit, patch, vec

WORLD = ART.with_name("garrison_grass.yml")
OUT = ART.with_name("planet_existing_grass_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetExistingGrass"
RSI = "Decals/Flora/flora_grass.rsi"


def blades(frame, peak):
    # A solid blade must stay entirely inside one fully painted source texel.
    # Split each four-pixel clump to retain both lit tips and shaded shoots.
    samples = []
    for y in range(0, 32, 4):
        for x in range(0, 32, 2):
            cells = [(u, v) for u in range(x, x+2) for v in range(y, y+4)
                     if frame.getpixel((u, v))[3] == 255]
            if not cells:
                continue
            anchor = max(cells, key=lambda p: sum(frame.getpixel(p)[:3]))
            rgb = frame.getpixel(anchor)[:3]
            weight = .3+.4*len(cells)/8+.3*max(rgb)/255
            samples.append((*anchor, rgb, weight))
    high = max(s[-1] for s in samples)
    for u, v, rgb, weight in samples:
        yield dict(label=f"blade {u} {v}", min=vec((u/32-.5, .5-(v+1)/32, 0)),
                   max=vec(((u+1)/32-.5, .5-v/32, peak*weight/high)),
                   color="#"+bytes(rgb).hex().upper(), shape="WedgeY" if (u+v)%2 else "WedgeYReverse")


def main(check):
    source = bm.resource_file(RSI)
    meta = json.loads((source/"meta.json").read_bytes())
    models = yaml.safe_load(WORLD.read_bytes())
    rows = []
    assert len(models) == 20
    for index, model in enumerate(models, 35503):
        assert model["referenceRsi"] == RSI
        state = model["referenceState"]
        image = Image.open(source/(state+".png")).convert("RGBA")
        assert image.size == (32, 32)
        uid = f"CMU3DPlanetGroundcoverSurface{index}"
        path = TEXTURES/(uid+".png")
        emit(path, bm.surfaces.png_bytes(image), check)
        rows.append(dict(type="cmu3DSurface", id=uid, atlasIndex=index,
                         texture="/"+path.relative_to(RESOURCES).as_posix()))
        peak = max(float(p["max"].split(",")[2]) for p in model["parts"])
        root = patch("Grass roots", (-.5, -.5, .012), (.5, .5, .014), uid, "XY", "#FFFFFF")
        model.update(parts=[root, *blades(image, peak)],
                     description="Original grass and shadow footprint. Tapered blades follow the painted tips and retain the previous peak height.")
    header = "# Original grass frames. Attribution in PlanetExistingGrass/LICENSE.txt.\n"
    emit(WORLD, (header+yaml.safe_dump(models, sort_keys=False, width=110)).encode(), check)
    emit(OUT, yaml.safe_dump(rows, sort_keys=False).encode(), check)
    credit = f"{RSI} {meta['license']} {meta['copyright']}\nGrass frames and sampled blade colours.\n"
    emit(TEXTURES/"LICENSE.txt", credit.encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
    print(len(models), "models,", len(rows), "surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
