"""Build the four ice-fragment arrangements from their original RSI scanlines."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODELS = bm.WORLD_SOURCE / "planet_ice_shards.yml"
ART = MODELS.with_name("planet_ice_shards_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetIceShards"
RSI = "_RMC14/Objects/Materials/shards.rsi"
LAYER = "enum.DamageStateVisualLayers.Base"
STATES = ("large", "medium", "small", "tiny")


def main(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    used = {int(index) for file in bm.WORLD_SOURCE.rglob("*.yml") if file != ART
            for index in re.findall(rb"(?m)^  atlasIndex: (\d+)", file.read_bytes())}
    art, models, strips = [], [], {}
    for state in STATES:
        assert {"name": state} in meta["states"]
        image = Image.open(folder / (state + ".png")).convert("RGBA")
        parts = []
        for y in range(image.height):
            x = 0
            while x < image.width:
                if not image.getpixel((x, y))[3]:
                    x += 1
                    continue
                left = x
                while x < image.width and image.getpixel((x, y))[3]:
                    x += 1
                # The upper row wraps the source pigment over the ridge and
                # its upper edge. A transparent underside avoids blending
                # the same translucent source pixel twice in a portable GLB.
                strip = Image.new("RGBA", (x-left, 2))
                strip.paste(image.crop((left, y, x, y+1)), (0, 0))
                key = strip.tobytes()
                if key not in strips:
                    index = 34620 + len(strips)
                    assert index <= 36863 and index not in used
                    sid = f"CMU3DPlanetIceShardSurface{index}"
                    file = TEXTURES / (sid + ".png")
                    emit(file, bm.surfaces.png_bytes(strip), check)
                    art.append(dict(type="cmu3DSurface", id=sid, atlasIndex=index,
                                    texture="/" + file.relative_to(RESOURCES).as_posix()))
                    strips[key] = sid
                # Wider cross-sections carry the thicker portion of each flake.
                height = (1 + .22 * (x-left)) / 32
                parts.append(patch("Ice facet", (left/32-.5, .5-(y+1)/32, 0),
                                   (x/32-.5, .5-y/32, height), strips[key], "XZ", "#FFFFFF"))
        models.append(dict(type="cmu3DModel", id="CMU3DPlanetIceShard"+state.title(), status="draft",
                           label=state.title()+" ice shards", referencePrototype="RMCShardIce",
                           referenceRsi=RSI, referenceState=state, sourceDirections=1, useEntityRotation=True,
                           randomSpriteLayer=LAYER, randomSpritePrototypes=["RMCShardIce"], parts=parts))
    emit(MODELS, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(TEXTURES/"LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(model), check)
    print(len(models), "ice arrangements,", len(art), "source strips")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check", action="store_true")
    main(args.parse_args().check)
