"""Sculpt the mapped cut flowers from their original loose-item sprites."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

MODELS = bm.WORLD_SOURCE / "planet_cut_flowers.yml"
ART = MODELS.with_name("planet_cut_flowers_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetCutFlowers"
FLOWERS = {
    "FoodPoppy": "Objects/Specific/Hydroponics/poppy.rsi",
    "FoodSunflower": "_RMC14/Objects/Kitchen/Plants/sunflower.rsi",
    "RMCHorizonFlower": "_RMC14/Objects/Clothing/Accessory/horizon_flower.rsi",
}


def regions(prototype, pixels):
    """Partition the visible print into petal, seed and leaf profiles."""
    y, x = np.indices(pixels.shape[:2])
    r, g = pixels[:, :, 0], pixels[:, :, 1]
    painted = pixels[:, :, 3] > 0
    if prototype == "RMCHorizonFlower":
        blue = painted & (pixels[:, :, 2] > g)
        leaves = painted & ~blue
        return [
            ("Stem and sepals", leaves & (g < 100), .021, "#333C24"),
            ("Leaf veins", leaves & (g >= 100), .031, "#586335"),
            ("Petal folds", blue & (r <= 50), .043, "#204576"),
            ("Petal blades", blue & (r == 64), .057, "#32619F"),
            ("Petal lips", blue & (r > 64), .071, "#4072B3"),
        ]
    if prototype == "FoodSunflower":
        green = painted & (r == 0) & (g > 0)
        stem = green & (x == 16)
        seed = painted & (y >= 4) & (y <= 10) & (r > 0) & (r < 255)
        petals = painted & ~green & ~seed
        inner = petals & ((x - 16)**2 + (y - 7)**2 < 28)
        return [
            ("Cut stem", stem, .015, "#006500"),
            ("Leaf blade", green & ~stem & (g == 128), .026, "#006500"),
            ("Leaf vein", green & ~stem & (g != 128), .033, "#005400"),
            ("Ray petal tips", petals & ~inner, .046, "#EF9900"),
            ("Ray petal bases", inner, .057, "#DC8700"),
            ("Seed disc rim", seed & (r == 131), .065, "#835207"),
            ("Seed disc", seed & (r != 131), .076, "#653400"),
        ]
    center = painted & (x >= 14) & (x <= 17) & (y >= 14) & (y <= 16) & (r < 130)
    anthers = painted & (g > 130)
    petals = painted & ~center & ~anthers
    # The dark petal seams sit below the upturned bright red lips.
    return [
        ("Petal folds", petals & (r < 165), .045, "#710109"),
        ("Petal blades", petals & (r >= 165) & (r < 219), .060, "#97000A"),
        ("Petal lips", petals & (r >= 219), .077, "#C20916"),
        ("Central cup", center, .052, "#471B1F"),
        ("Anthers", anthers, .068, "#A69648"),
    ]


def main(check):
    others = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (MODELS, ART)]
    taken = {int(s) for raw in others for s in re.findall(rb"(?m)^  atlasIndex: (\d+)", raw)}
    models, art, credits = [], [], []
    for prototype, rsi in FLOWERS.items():
        assert not any(re.search(rb"(?m)^  - " + prototype.encode() + rb"\r?$", raw) for raw in others)
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / "meta.json").read_bytes())
        state = "icon" if prototype == "RMCHorizonFlower" else "produce"
        assert {"name": state} in meta["states"]
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
        pixels = np.asarray(Image.open(folder / (state + ".png")).convert("RGBA"))
        parts, covered = [], np.zeros((32, 32), dtype=bool)
        for label, mask, height, color in regions(prototype, pixels):
            assert mask.any() and not (covered & mask).any(), label
            covered |= mask
            for (l, t, r, b), _ in rectangles(mask.astype(int)):
                parts.append(dict(label=label, min=vec((l/32-.5, .5-b/32, 0)),
                                  max=vec((r/32-.5, .5-t/32, height-.001)), color=color))
            ys, xs = np.where(mask)
            l, t, r, b = xs.min(), ys.min(), xs.max()+1, ys.max()+1
            skin = pixels.copy()
            skin[~mask] = 0
            slot = 34800 + len(art)
            assert slot not in taken and slot <= 36863
            surface = f"CMU3DPlanetCutFlowerSurface{slot}"
            path = TEXTURES / (surface + ".png")
            emit(path, bm.surfaces.png_bytes(Image.fromarray(skin[t:b, l:r])), check)
            art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                            texture="/" + path.relative_to(RESOURCES).as_posix()))
            parts.append(patch(label + " face", (l/32-.5, .5-b/32, height-.001),
                               (r/32-.5, .5-t/32, height), surface, "XY", "#FFFFFF"))
        assert np.array_equal(covered, pixels[:, :, 3] > 0) and len(parts) <= 128
        label = "Blue horizon flower" if prototype == "RMCHorizonFlower" else prototype[4:]
        models.append(dict(type="cmu3DModel", id="CMU3DPlanet"+prototype, label=label,
                           status="draft", referencePrototype=prototype, sourcePrototypes=[prototype],
                           referenceRsi=rsi, referenceState=state, placement="surface",
                           sourceDirections=1, sourceSpriteRotates=True, sourceSpriteOffset="0,0",
                           useEntityRotation=True, parts=parts,
                           spriteStates={state: dict(frames=[dict(parts=deepcopy(parts))], delays=[1.])}))
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(MODELS, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(TEXTURES / "LICENSE.txt", "\n".join(credits).encode(), check)
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT / (model["id"] + ".glb"), bm.glb_bytes(model), check)
        print(model["id"], len(model["parts"]), "parts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
