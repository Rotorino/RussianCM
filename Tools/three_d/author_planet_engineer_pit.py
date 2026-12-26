"""Charon's climbable engineer pit. All geometry is relative to the saved anchor."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

SOURCE = bm.WORLD_SOURCE / "planet_engineer_pit.yml"
ART = SOURCE.with_name("planet_engineer_pit_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetEngineerPit"
RSI = "CMU14/Structures/CharonsCrucible/engineerpit.rsi"
PROTO = "CMUCharonsCruciblePropEngineerRuinsLargePit"
MODEL = "CMU3DPlanetEngineerPit"


def sections(image):
    y, x = np.indices(image.shape[:2])
    # The hole fixture covers the dark center from column 18 to 78 and
    # row 22 to 60. Step down from the carved coping to the shadow below.
    # Four-pixel masonry courses keep the silhouette exact within the box budget.
    y = (y // 4) * 4 + 1.5
    radius = ((x+.5-48)/30)**2 + ((y+.5-41)/19)**2
    levels = np.select([radius < 1, radius < 1.61], [1, 14], default=27)
    levels[image[:, :, 3] == 0] = 0
    for row, col in zip(*np.nonzero(levels)):
        t, l = int(row), int(col)
        height = int(levels[t, l])
        if not height:
            continue
        r, b = l+1, t+1
        while r < min(l+32,96) and levels[t,r] == height:
            r += 1
        while b < min(t+32,96) and np.all(levels[b,l:r] == height):
            b += 1
        levels[t:b,l:r] = 0
        yield l,t,r,b,height


def generate(check):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert meta["states"] == [{"name": "pit"}]
    image = np.asarray(Image.open(folder/"pit.png").convert("RGBA"))
    assert image.shape == (96,96,4) and set(np.unique(image[:,:,3])) == {0,255}
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    parts, art, known = [], [], {}
    for i,(l,t,r,b,z) in enumerate(sections(image)):
        crop = image[t:b,l:r]
        key = crop.shape, crop.tobytes()
        if key not in known:
            slot = 30501 + len(art)
            assert slot < 30751 and slot not in used, slot
            surface = f"CMU3DPlanetEngineerPitFace{slot}"
            path = DIR / (surface+".png")
            emit(path, bm.surfaces.png_bytes(Image.fromarray(crop)), check)
            art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                            texture="/" + path.relative_to(RESOURCES).as_posix()))
            known[key] = surface
        # The 96-pixel source is centered at the sprite offset (32,38).
        parts.append(patch(f"Stone course {i}", ((l-16)/32,(86-b)/32,0),
                           ((r-16)/32,(86-t)/32,z/32), known[key], "XY", "#FFFFFF"))
    model = dict(type="cmu3DModel", id=MODEL, label="Engineer temple pit", status="draft",
                 sourcePrototypes=[PROTO], referencePrototype=PROTO, referenceRsi=RSI,
                 referenceState="pit", sourceDirections=1, useEntityRotation=True, parts=parts)
    emit(SOURCE, yaml.safe_dump([model], sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(DIR/"LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    checked, = bm.load_models(SOURCE)
    emit(bm.OUTPUT/(MODEL+".glb"), bm.glb_bytes(checked), check)
    print(len(parts), len(art))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(parser.parse_args().check)
