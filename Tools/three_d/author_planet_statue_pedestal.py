"""Reconstruct the tinted Hunter statue pedestal from its cap and rune-carved front."""
import argparse
from copy import deepcopy
from itertools import groupby
import json
import re

import numpy as np
from PIL import Image, ImageColor
import yaml

import build_models as bm
from author_planet_statues import RSI
from author_planet_terrain_flora import RESOURCES, emit, patch, vec
import inventory

PROTO = "CMUHunterShipPlacedObjStructurePropHunterAncientTempleSmallStatueBaseColorableSmallStatueOffset0x4"
MODELS = bm.WORLD_SOURCE / "planet_statue_pedestal.yml"
ART = MODELS.with_name("planet_statue_pedestal_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetStatuePedestal"
MODEL = "CMU3DPlanetHunterStatuePedestal"


GIANT_PROTO = "CMUHunterShipPlacedObjStructurePropHunterAncientTempleGiantStatueBaseColorableStatueBaseBOffset16x16"
GIANT_MODEL = "CMU3DPlanetColossalStatuePedestal"
GIANT_MODELS = MODELS.with_name("planet_colossal_statue_pedestal.yml")
GIANT_ART = MODELS.with_name("planet_colossal_statue_pedestal_art.yml")


def main(check, *, colossal=False):
    prototype, model_id, models, artwork, textures, rsi, seam, first_slot = (
        (GIANT_PROTO, GIANT_MODEL, GIANT_MODELS, GIANT_ART, TEXTURES.with_name("PlanetColossalStatuePedestal"),
         "CMU14/HunterShip/obj/structures/props/hunter/ancientsatuebase.rsi", 50, 35220)
        if colossal else (PROTO, MODEL, MODELS, ART, TEXTURES, RSI, 17, 35200))

    raws = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (models, artwork)]
    occupied = {int(s) for raw in raws for s in re.findall(rb"(?m)^  atlasIndex: (\d+)", raw)}
    assert not any(re.search(rb"(?m)^  - "+prototype.encode()+rb"\r?$", raw) for raw in raws)
    definitions = RESOURCES / "Prototypes/CMU14/Maps/Ships/HunterShip/huntership_visuals.yml"
    definition = next(d for d in inventory.load_yaml(definitions.read_bytes()) if d["id"] == prototype)
    sprite = inventory.component_map(definition)["Sprite"]
    layer, = sprite["layers"]
    state, tint = layer["state"], layer["color"]
    assert sprite["sprite"] == rsi and sprite["noRot"] and sprite["enableOverrideDir"]
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert {"name":state} in meta["states"]
    pixels = np.asarray(Image.open(folder/(state+".png")).convert("RGBA"), dtype=np.uint32)
    paint = ((pixels * ImageColor.getcolor(tint, "RGBA") + 127)//255).astype(np.uint8)
    image = Image.fromarray(paint)
    mask = paint[:,:,3] != 0
    art, parts = [], []

    def skin(label, rect, low, high, axis):
        slot = first_slot + len(art)
        assert slot not in occupied and slot <= 36863
        sid = f"CMU3DPlanetStatuePedestalSurface{slot}"
        file = textures/(sid+".png")
        emit(file, bm.surfaces.png_bytes(image.crop(rect)), check)
        art.append(dict(type="cmu3DSurface", id=sid, atlasIndex=slot, texture="/"+file.relative_to(RESOURCES).as_posix()))
        parts.append(patch(label, low, high, sid, axis, "#FFFFFF"))

    # The seam separates the cap from the runes. The lower
    # stone courses project onto its vertical front. In the source view y+z
    # gives the same screen coordinate on both sides of this seam.
    bottom = image.getbbox()[3]
    mid = image.width // 2
    z = (bottom-seam)/32
    front = (mid-bottom)/32
    for top, group in groupby(range(image.width), key=lambda x: int(np.argmax(mask[:,x])) if mask[:,x].any() else None):
        xs = list(group)
        if top is None:
            continue
        l,r = xs[0],xs[-1]+1
        assert mask[top:bottom,l:r].all()
        x0,x1 = (l-mid)/32,(r-mid)/32
        back = (mid-top)/32-z
        parts.append(dict(label="Stone course", min=vec((x0,front+.001,0)), max=vec((x1,back,z-.001)),
                          color="#" + bytes(paint[seam+5,l,:3]).hex().upper()))
        skin("Rune-carved front", (l,seam,r,bottom), (x0,front,0),(x1,front+.001,z),"XZ")
        skin("Central cap" if l <= mid < r else "Beveled cap", (l,top,r,seam),
             (x0,front,z-.001),(x1,back,z),"XY")
    model = dict(type="cmu3DModel",id=model_id,label=definition["name"],status="draft",
                 sourcePrototypes=[prototype],referencePrototype=prototype,referenceRsi=rsi,referenceState=state,
                 sourceDirections=1,referenceDirection=0,sourcePinnedFacing=True,sourceSpriteOffset=sprite["offset"],
                 groundOffset=sprite["offset"],referenceTint=tint,supportSurface="Central cap",
                 parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
    emit(models,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(artwork,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(textures/"LICENSE.txt",f"{rsi} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    checked, = bm.load_models(models)
    emit(bm.OUTPUT/(model_id+".glb"),bm.glb_bytes(checked),check)
    print(len(parts),"pedestal parts;",int(mask.sum()),"source texels")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--colossal", action="store_true")
    args = parser.parse_args()
    main(args.check, colossal=args.colossal)
