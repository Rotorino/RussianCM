"""Build the headstone, timber cross, burial mounds and excavated soil from their RSIs."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODELS = bm.WORLD_SOURCE / "planet_stone_grave.yml"
ART = MODELS.with_name("planet_stone_grave_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetStoneGrave"
RSI = "Structures/Storage/Crates/stone_grave.rsi"
MODEL = "CMU3DPlanetStoneGrave"


WOOD_MODELS = MODELS.with_name("planet_wooden_grave.yml")
WOOD_ART = MODELS.with_name("planet_wooden_grave_art.yml")
WOOD_MODEL = "CMU3DPlanetWoodenGrave"
WOOD_RSI = "Structures/Storage/Crates/wooden_grave.rsi"


def main(check, wooden=False):
    proto = "CrateWoodenGrave" if wooden else "CrateStoneGrave"
    model_id, rsi = (WOOD_MODEL, WOOD_RSI) if wooden else (MODEL, RSI)
    models_file, art_file = (WOOD_MODELS, WOOD_ART) if wooden else (MODELS, ART)
    textures = TEXTURES.with_name("PlanetWoodenGrave") if wooden else TEXTURES
    other = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (models_file, art_file)]
    used = {int(slot) for data in other for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)", data)}
    assert not any(re.search(rb"(?m)^  - " + proto.encode() + rb"\r?$", data) for data in other)
    folder = bm.resource_file(rsi)
    meta = json.loads((folder / "meta.json").read_bytes())
    art, strips, poses = [], {}, {}

    if wooden:
        # Both source RSIs use the same burial soil. Reuse all identical strips.
        for entry in yaml.safe_load(ART.read_bytes()):
            file = RESOURCES / entry["texture"].lstrip("/")
            strips[Image.open(file).convert("RGBA").tobytes()] = entry["id"]

    def surface(strip):
        key = strip.tobytes()
        if key not in strips:
            index = (34760 if wooden else 34640) + len(art)
            assert index not in used and index <= 36863
            sid = f"{model_id}Surface{index}"
            file = textures / (sid + ".png")
            emit(file, bm.surfaces.png_bytes(strip), check)
            art.append(dict(type="cmu3DSurface", id=sid, atlasIndex=index, texture="/"+file.relative_to(RESOURCES).as_posix()))
            strips[key] = sid
        return strips[key]

    for state in ("closed", "open"):
        src = Image.alpha_composite(Image.open(folder/"base.png").convert("RGBA"), Image.open(folder/(state+".png")).convert("RGBA"))
        pixels = np.asarray(src)
        if wooden:
            # The five original timber shades share a blue channel of six.
            timber = np.asarray(Image.open(folder/"closed.png").convert("RGBA"))
            marker_mask = (timber[:,:,3] > 0) & (timber[:,:,2] == 6)
        else:
            marker_mask = (pixels[:,:,3] > 0) & (pixels[:,:,2] > 40)
        soil = (pixels[:,:,3] > 0) & ~marker_mask
        parts = []
        for mask, marker in ((marker_mask, True), (soil, False)):
            for x in range(src.width):
                edges = np.flatnonzero(np.diff(np.r_[False, mask[:,x], False]))
                for t,b in edges.reshape(-1, 2).tolist():
                    if marker:
                        cap = min(2, b-t)
                        z = (17-t-cap)/32
                        base_z = (17-b)/32
                        label = "Timber cross" if wooden else "Inscribed headstone"
                    else:
                        # The source moves three heaps to the right of the
                        # opening. The dark central soil lies in a shallow well.
                        loose = state == "open" and x >= 22
                        depth = min(x-8, 21-x) if not loose else min(x-21, 32-x)
                        height = min(max(1, b-t-1), max(1, min(4, depth)))
                        if state == "open" and 12 <= x <= 18 and not loose:
                            height = 1
                        cap = max(1, b-t-height)
                        z = (b-t-cap+.125)/32
                        base_z = .125/32
                        label = "Excavated soil" if loose else "Burial soil"
                    # Source rows project along y + z. Split each column at
                    # its actual change from the upward face to the front face.
                    # A 1/1024 cap encodes one positive half-size unit in first person.
                    x0,x1 = x/32-.5,(x+1)/32-.5
                    back,front = .5-t/32-z,.5-(t+cap)/32-z
                    parts.append(patch(label+" crown",(x0,front,z-1/1024),(x1,back,z),
                                       surface(src.crop((x,t,x+1,t+cap))),"XY","#FFFFFF"))
                    if cap < b-t:
                        parts.append(patch(label+" face",(x0,front,base_z),(x1,back,z-1/1024),
                                           surface(src.crop((x,t+cap,x+1,b))),"XZ","#FFFFFF"))
        poses[state] = dict(frames=[dict(parts=parts)], delays=[1.])
    model = dict(type="cmu3DModel", id=model_id, label="Wooden grave" if wooden else "Stone grave", status="draft", sourcePrototypes=[proto],
                 referencePrototype=proto, referenceRsi=rsi, referenceState="closed", sourceDirections=1,
                 sourceSpriteOffset="0,0", parts=deepcopy(poses["closed"]["frames"][0]["parts"]), spriteStates=poses)
    emit(models_file, yaml.safe_dump([model], sort_keys=False).encode(), check)
    emit(art_file, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(textures/"LICENSE.txt", f"{rsi} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    model, = bm.load_models(models_file)
    emit(bm.OUTPUT/(model_id+".glb"), bm.glb_bytes(model), check)
    print(proto, {s:len(p["frames"][0]["parts"]) for s,p in poses.items()}, "source strips:", len(art))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    opts = parser.parse_args()
    main(opts.check)
    main(opts.check, wooden=True)
