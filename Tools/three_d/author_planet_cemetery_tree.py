"""Bosenmori cemetery tree. Retain the three independent saved sprite origins."""
import argparse
import json
import re

import numpy as np
import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODELS = bm.WORLD_SOURCE / "planet_cemetery_tree.yml"
ART = MODELS.with_name("planet_cemetery_tree_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetCemeteryTree"
# The two crown cells are four tiles north of the trunk origin. The first
# painted root ends on source row 80. Both crown frames meet the trunk at row 0.
SOURCES = (
    ("Roots", "4dc3d2c33038e3e8", "2d664010414830459f89", 0, 0),
    ("West", "6c1bc5e4b4ff80f5", "42c03510511942aca9a1", -3, 4),
    ("East", "d77fab66ca178a9b", "eb56a0d13d9d1e85e3a4", 1, 4),
)


def main(check):
    for f in bm.WORLD_SOURCE.glob("*.yml"):
        if f in (MODELS, ART):
            continue
        raw = f.read_bytes()
        if any(27520 <= int(s) < 27670 for s in re.findall(rb"(?m)^  atlasIndex: (\d+)", raw)):
            raise ValueError(f"Cemetery tree slot conflict in {f}")
        for _, key, *_ in SOURCES:
            if b"  - CMUBosenmoriExact"+key.encode() in raw:
                raise ValueError(f"Tree already bound by {f}")
    models, art, licenses = [], [], []
    for section, key, folder, east, north in SOURCES:
        proto = "CMUBosenmoriExact" + key
        rsi = f"CMU14/Bosenmori/Exact/{folder}.rsi"
        path = bm.resource_file(rsi)
        meta = json.loads((path/"meta.json").read_bytes())
        assert meta["size"] == {"x":128,"y":128} and meta["states"] == [{"name":"source"}]
        licenses.append(f"{rsi} source ({meta['license']})\n{meta['copyright']}\n")
        rgba = np.asarray(Image.open(path/"source.png").convert("RGBA"))
        parts = []
        # Carve around holes in the original branches. Depth is inferred from the
        # branch density and distance to the stem. Adjacent sections share a spine.
        for top in range(0,128,16):
            for left in range(0,128,16):
                crop = rgba[top:top+16,left:left+16]
                rows, cols = np.where(crop[:,:,3])
                if not len(rows):
                    continue
                x0,y0,x1,y1 = cols.min(),rows.min(),cols.max()+1,rows.max()+1
                skin = crop[y0:y1,x0:x1]
                slot = 27520+len(art)
                assert slot < 27670
                sid = f"CMU3DPlanetTreesSurface{slot}"
                png = TEXTURES/(sid+".png")
                emit(png,bm.surfaces.png_bytes(Image.fromarray(skin)),check)
                art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,
                                texture="/"+png.relative_to(RESOURCES).as_posix()))
                center = east+(left+8)/32-2
                depth = .025 + .08*len(rows)/256 + .042/(1+center*center)
                spine = 1.32-north
                height = 81+32*north
                parts.append(patch(f"{section} {left} {top}",
                    ((left+x0)/32-1,spine-depth,(height-top-y1)/32),
                    ((left+x1)/32-1,spine+depth,(height-top-y0)/32),sid,"XZ","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanetCemeteryTree"+section,
                           label="Bosenmori cemetery tree "+section.lower(),status="draft",
                           sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,
                           referenceState="source",sourceDirections=1,parts=parts))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt","\n".join(licenses).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print([len(m["parts"]) for m in models],len(art),"surfaces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
