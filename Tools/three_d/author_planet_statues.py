"""Build the mapped sandstone and gray warrior statues from the four CM13 drawings."""
import argparse
from copy import deepcopy
import json
import math
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, vec
import inventory
from map_fixture_batch import RSI_YAW_OFFSET
from planet_statue_shapes import shape
from sprite_states import vector2

MODELS = bm.WORLD_SOURCE / "planet_statues.yml"
ART = MODELS.with_name("planet_statues_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetStatues"
RSI = "CMU14/Yautja/Structures/ancientsmallstatue.rsi"
DIRECTIONS = ("South", "North", "East", "West")
PATTERN = rb"(?m)^- proto: (\w*Ancientsmallstatue\w+)\r?$"


def main(check):
    mapped = {p.decode() for path in (RESOURCES / "Maps").rglob("*.yml")
              for p in re.findall(PATTERN, path.read_bytes())}
    others = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (ART, MODELS)]
    slots = {int(s) for raw in others for s in re.findall(rb"(?m)^  atlasIndex: (\d+)", raw)}
    assert not any(re.search(rb"(?m)^  - \w*Ancientsmallstatue\w+\r?$", raw) for raw in others)
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / "meta.json").read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"])
    models, art, skins, poses = [], [], {}, {}

    def register(image):
        key = image.shape, image.tobytes()
        if key not in skins:
            slot = 35000 + len(art)
            assert slot not in slots and slot <= 36863
            surface = f"CMU3DPlanetStatueSurface{slot}"
            path = TEXTURES / (surface+".png")
            emit(path, bm.surfaces.png_bytes(Image.fromarray(image)), check)
            art.append(dict(type="cmu3DSurface", id=surface, atlasIndex=slot,
                            texture="/" + path.relative_to(RESOURCES).as_posix()))
            skins[key] = surface
        return skins[key]

    for prototype in sorted(mapped):
        definition = resolver.resolve(prototype)
        components = inventory.component_map(definition)
        sprite = components["Sprite"]
        layer, = sprite["layers"]
        state = layer["state"]
        assert layer == {"state": state} and sprite["sprite"] == RSI
        assert {"name": state, "directions": 4} in meta["states"]
        sheet = np.asarray(Image.open(folder / (state+".png")).convert("RGBA"))
        assert sheet.shape == (64, 64, 4)
        frames = [sheet[d//2*32:(d//2+1)*32, d%2*32:(d%2+1)*32] for d in range(4)]
        pinned = sprite.get("enableOverrideDir", False)
        if pinned:
            assert sprite["noRot"]
            directions = [DIRECTIONS.index(sprite["overrideDir"])]
            ids = ["CMU3DPlanet"+prototype]
        else:
            directions = range(4)
            ids = ["CMU3DPlanet"+prototype+d for d in DIRECTIONS]
        for uid, direction in zip(ids, directions):
            if (state, direction) not in poses:
                poses[state, direction] = shape(frames, direction, register)
            parts = deepcopy(poses[state, direction])
            offset = sprite.get("offset", "0,0")
            model = dict(type="cmu3DModel", id=uid, label=definition["name"], status="draft",
                         sourcePrototypes=[prototype] if pinned or direction == 0 else [],
                         referencePrototype=prototype, referenceRsi=RSI, referenceState=state,
                         sourceDirections=4, referenceDirection=direction, sourceSpriteOffset=offset,
                         parts=parts, spriteStates={state: dict(frames=[dict(parts=deepcopy(parts))], delays=[1.])})
            if pinned:
                # The stock upright sprite can extend into the next tile.
                # Keep its physical stone within the original solid fixture.
                box = list(map(float, components["Fixtures"]["fixtures"]["fix1"]["shape"]["bounds"].split(",")))
                wanted = vector2(offset)
                fitted = []
                for i in (0,1):
                    near = min(float(p["min"].split(",")[i]) for p in parts)
                    far = max(float(p["max"].split(",")[i]) for p in parts)
                    lo = math.ceil(32*(box[i]-near))/32
                    hi = math.floor(32*(box[i+2]-far))/32
                    assert lo <= hi
                    fitted.append(min(hi,max(lo,wanted[i])))
                model.update(sourcePinnedFacing=True, groundOffset=vec(fitted), referenceTint="#FFFFFF")
            else:
                model.update(directionalModels=ids.copy(), sourceSpriteRotates=True, yawOffset=RSI_YAW_OFFSET[direction])
            models.append(model)
    emit(MODELS, yaml.safe_dump(models, sort_keys=False).encode(), check)
    emit(ART, yaml.safe_dump(art, sort_keys=False).encode(), check)
    emit(TEXTURES / "LICENSE.txt", f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(), check)
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT / (model["id"]+".glb"), bm.glb_bytes(model), check)
    print(len(mapped), "mapped statue prototypes,", len(models), "models,", len(art), "surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
