"""Author the stationary Hybrisa concrete planter from the original 32 by 64 state."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODEL = "CMU3DConcretePlanter"
SOURCE = bm.WORLD_SOURCE / "garrison_interiors.yml"
ART = bm.WORLD_SOURCE / "planet_concrete_planter_art.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetConcretePlanter"
RSI = "_RMC14/Structures/Furniture/hybrisa_planter.rsi"
FIRST = 36660


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    frame = Image.open(folder/"planter.png").convert("RGBA")
    assert frame.size == (32, 64) and meta["states"] == [{"name": "planter"}]
    occupied = {int(i) for path in bm.WORLD_SOURCE.parent.rglob("*.yml") if path != ART
                for i in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", path.read_bytes())}
    surfaces, parts = [], []
    proof = Image.new("RGBA", frame.size)

    def add(label, rect, lower, upper, image=None):
        left, top, right, bottom = rect
        if image is None:
            image = frame.crop(rect)
            assert not proof.crop(rect).getbbox()
        assert image.getbbox() and image.size == (right-left, bottom-top)
        proof.alpha_composite(image, (left, top))
        slot = FIRST + len(parts)
        if slot in occupied or slot > 36689:
            raise ValueError(f"Unavailable concrete planter surface {slot}")
        name = f"CMU3DPlanetConcretePlanterSurface{slot}"
        path = FOLDER / (name+".png")
        emit(path, bm.surfaces.png_bytes(image), check)
        surfaces.append(dict(type="cmu3DSurface", id=name, atlasIndex=slot,
                             texture="/"+path.relative_to(RESOURCES).as_posix()))
        # The RSI is centered half a tile north of the stationary entity pivot.
        parts.append(patch(label, ((left-16)/32, (48-bottom)/32, lower),
                           ((right-16)/32, (48-top)/32, upper), name, "XY", "#FFFFFF"))

    for side, left, right in (("west", 1, 10), ("east", 21, 30)):
        add(side+" rear finial", (left, 5, right, 13), .46, .65)
    add("back rail", (10, 8, 21, 13), .46, .60)
    for side, left, right in (("west", 1, 7), ("east", 24, 30)):
        add(side+" raised shoulder", (left, 13, right, 23), .14, .60)
        add(side+" recessed side", (left, 23, right, 42), .14, .565)
    add("recessed bed", (7, 13, 24, 23), .14, .51)
    add("trough", (7, 23, 24, 42), .14, .51)
    for side, left, right in (("west", 1, 9), ("east", 22, 30)):
        add(side+" carved rim", (left, 42, right, 50), .14, .625)
        add(side+" front foot", (left, 50, right, 64), 0, .48)
    add("front rail", (9, 42, 22, 50), .14, .575)
    add("front apron", (9, 50, 22, 61), .14, .43)
    # Hold up the back of the basin. The feet stay inside its opaque projection.
    for side, left in (("west", 9), ("east", 19)):
        add(side+" rear foot", (left, 20, left+3, 24), 0, .14, frame.crop((left,20,left+3,24)))
    # Lift only green source pixels. Preserve openings and keep soil below the leaves.
    for index, (start, end, height) in enumerate(((13,20,.72), (20,27,.67), (27,34,.75), (34,42,.69))):
        leaves = frame.crop((7, start, 24, end))
        for y in range(leaves.height):
            for x in range(leaves.width):
                r,g,b,a = leaves.getpixel((x,y))
                if g <= r+9 or g <= b:
                    leaves.putpixel((x,y), (0,0,0,0))
        add(f"leaf cluster {index+1}", (7,start,24,end), .51, height, leaves)

    assert proof.getchannel("A").tobytes() == frame.getchannel("A").tobytes()
    assert Image.composite(proof, frame, frame.getchannel("A")).tobytes() == frame.tobytes()
    source = SOURCE.read_text(encoding="utf-8")
    start = source.index("- type: cmu3DModel\n  id: "+MODEL+"\n")
    end = source.index("\n- type:", start)
    model, = yaml.safe_load(source[start:end])
    assert model["sourcePrototypes"] == ["RMCPlanter"]
    model.update(referencePrototype="RMCPlanter", referenceRsi=RSI, referenceState="planter", parts=parts,
                 description="Stationary concrete planter with sculpted cap, two rails and raised leaf clusters. Heights and hidden surfaces are inferred.")
    emit(SOURCE, (source[:start]+yaml.safe_dump([model], sort_keys=False).rstrip()+source[end:]).encode(), check)
    emit(ART, yaml.safe_dump(surfaces, sort_keys=False).encode(), check)
    emit(FOLDER/"LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(bm.OUTPUT/(MODEL+".glb"), bm.glb_bytes(bm.validate_model(model)), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
