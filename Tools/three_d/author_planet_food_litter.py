"""Source-cut paper folds and a hollow discarded tube on Charon and Lasalle."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

SOURCE = bm.WORLD_SOURCE / "planet_food_litter.yml"
ART = SOURCE.with_name("planet_food_litter_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetFoodLitter"
NAMES = ("BurgerWrapper", "BurritoWrapper", "CardboardTube", "EatBar", "HotdogWrapper", "Jerky")


def profile(name):
    y, x = np.indices((32, 32))
    if name == "Jerky":
        # Crimped seams, thin film rim and the filled middle of the sealed pouch.
        return np.select([(y == 9) | (y == 25), (x < 12) | (x >= 20)], [1, 2], default=3)
    if name == "CardboardTube":
        # Diagonal cylinder with an inset dark opening at the southwest end.
        band = abs(x + y - 31)
        return np.select([(x < 11) & (y > 20) & (band <= 1), band < 2, band == 2],
                         [2, 9, 7], default=4)
    if name == "BurgerWrapper":
        # Detached right strip and the two creases of the larger L-shaped flap.
        return np.select([x >= 21, (y < 16) & (x >= 11), (y == 17) | (y == 18)],
                         [2, 3, 4], default=1)
    if name == "EatBar":
        return np.select([y < 16, (x > 14) & (x < 18)], [2, 5], default=3)
    # The hotdog and burrito wrappers have the same folds at different pivots.
    y = y - (2 if name == "HotdogWrapper" else 0)
    return np.select([x + y < 24, y > 17, x == 20, (x > 14) & (x < 19)],
                     [2, 1, 4, 3], default=2)


def generate(check):
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    art, models, credits, known = [], [], [], {}
    # Keep the original 109 mask assignments stable when the west flap splits a mask.
    next_fold = 29109
    for name in NAMES:
        proto = "CMUFoodSnackJerky" if name == "Jerky" else "CMUTrash" + name
        rsi = "CMU14/Objects/CM13/" + proto + ".rsi"
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / "meta.json").read_bytes())
        assert meta["states"] == [{"name": "icon"}]
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
        image = np.asarray(Image.open(folder / "icon.png").convert("RGBA"))
        assert image.shape == (32, 32, 4)
        heights = profile(name)
        parts = []
        # Disjoint masks. Preserve the exact original byte as material opacity,
        # leaving the texture binary for native cutout and the GLB facing exterior.
        for level, alpha in sorted(set(zip(heights.ravel().tolist(), image[:, :, 3].ravel().tolist()))):
            if not alpha:
                continue
            mask = (heights == level) & (image[:, :, 3] == alpha)
            ys, xs = np.where(mask)
            region = np.s_[ys.min():ys.max()+1, xs.min():xs.max()+1]
            original = image[region].copy()
            original[:, :, 3] = 255
            original[~mask[region]] = 0
            family = original.shape, original.tobytes()
            fold = np.zeros_like(mask)
            if name == "BurgerWrapper":
                fold[:19, :13] = mask[:19, :13]
            pieces = [(mask, "", False)]
            if fold.any():
                pieces = [(fold, "", True)]
                if (mask & ~fold).any():
                    pieces.append((mask & ~fold, " hem", False))
            for mask, suffix, raised in pieces:
                key = family, suffix
                ys, xs = np.where(mask)
                l, r, t, b = int(xs.min()), int(xs.max()+1), int(ys.min()), int(ys.max()+1)
                crop = image[t:b, l:r].copy()
                crop[:, :, 3] = 255
                crop[~mask[t:b, l:r]] = 0

                if key not in known:
                    if suffix:
                        slot = next_fold
                        next_fold += 1
                    else:
                        slot = 29000 + len(known) - (next_fold - 29109)
                        if slot >= 29109:
                            raise ValueError("Primary mask range exhausted")
                    if slot in used or slot >= 29500:
                        raise ValueError(f"Unavailable food litter slot {slot}")
                    surface = f"CMU3DPlanetFoodLitterSurface{slot}"
                    path = DIR / (surface + ".png")
                    emit(path, bm.surfaces.png_bytes(Image.fromarray(crop)), check)
                    art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                                    texture="/" + path.relative_to(RESOURCES).as_posix()))
                    known[key] = surface
                # The west flap curls up from the fold and bridges a thin packet.
                # Keep existing source masks and slots, including the loose right strip.
                base = 0
                top = level / (256 if name == "Jerky" else 64)
                if raised:
                    base = 3 / 256
                    top = max(top, 6 / 256)
                part = patch(f"{name} relief {level} opacity {alpha}{suffix}", (l/32-.5, .5-b/32, base),
                             (r/32-.5, .5-t/32, top), known[key], "XY", f"#FFFFFF{alpha:02X}")
                if alpha < 255:
                    part["singleSided"] = True
                parts.append(part)
        models.append(dict(type="cmu3DModel", id="CMU3DPlanet"+proto[3:],
                           label="Sealed jerky packet" if name == "Jerky" else "Discarded "+name,
                           status="draft", sourcePrototypes=[proto], referencePrototype=proto,
                           referenceRsi=rsi, referenceState="icon", sourceDirections=1, placement="surface",
                           useEntityRotation=True, parts=parts))
    emit(SOURCE, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(DIR/"LICENSE.txt", "\n".join(credits).encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(SOURCE):
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(model), check)
    print(len(art), "surfaces", [len(m["parts"]) for m in models])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
