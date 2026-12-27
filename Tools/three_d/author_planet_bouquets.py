"""Model the two mapped memorial bouquets with solid stems, wrapping and petals."""
import argparse
import json
from itertools import groupby

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import emit, vec

MODELS = bm.WORLD_SOURCE / "planet_bouquets.yml"
SOURCES = {"Lily": "funeral", "Poppy": "poppy"}


def profile(x, y, color):
    # Both icons run diagonally from the flower cluster to the lower right stems.
    r, g, b, _ = color
    if x + y >= 40:
        return "Bound stems", 1 if g > r else 1.5
    if g > r:
        return "Leaf", 2
    if x + y >= 35:
        return "Wrapping", 2.5
    # Raised center and curled edges, with highlighted petals above the shaded ones.
    rise = max(0, 3 - (abs(x - 14) + abs(y - 15)) // 2)
    return "Petals", 2 + rise + (max(r, g, b) // 100) / 2


def build(check):
    models, credits = [], []
    for flower, name in SOURCES.items():
        rsi = f"_RMC14/Objects/Misc/Bouqets/{name}.rsi"
        source = bm.resource_file(rsi)
        meta = json.loads((source / "meta.json").read_bytes())
        credits.append(f"{rsi} icon ({meta['license']})\n{meta['copyright']}\n")
        image = Image.open(source / "icon.png").convert("RGBA")
        assert image.size == (32, 32)
        parts = []
        for y in range(32):
            def sample(x):
                pixel = image.getpixel((x, y))
                assert pixel[3] in (0, 255)
                return (pixel, *profile(x, y, pixel)) if pixel[3] else None
            for style, run in groupby(range(32), key=sample):
                if style is None:
                    continue
                pixel, label, height = style
                xs = list(run)
                parts.append(dict(label=label, color="#%02X%02X%02X" % pixel[:3],
                                  min=vec(((xs[0]-16)/32, (15-y)/32, 0)),
                                  max=vec(((xs[-1]-15)/32, (16-y)/32, height/32))))
        proto = "RMCBouqet" + flower
        model = dict(type="cmu3DModel", id="CMU3DPlanetBouquet"+flower, label=flower+" bouquet",
                     status="draft", sourcePrototypes=[proto], referencePrototype=proto,
                     referenceRsi=rsi, referenceState="icon", useEntityRotation=True,
                     parts=parts)
        models.append(model)
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(bm.validate_model(model)), check)
        print(proto, len(parts))
    emit(MODELS, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(bm.OUTPUT/"SOURCES_PLANET_BOUQUETS.md", ("# Original CM14 bouquet artwork\n\n"+"\n".join(credits)).encode(), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    build(parser.parse_args().check)
