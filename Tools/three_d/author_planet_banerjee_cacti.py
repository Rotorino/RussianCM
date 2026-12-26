"""Banerjee cactus clusters. Each disconnected stem has its own ground anchor."""
import argparse
import json
import re

import yaml
from PIL import Image

import build_models as bm
from author_planet_scenery import components, extent
from author_planet_terrain_flora import RESOURCES, emit, patch, vec
from planet_botanical_shapes import cut

WORLD = bm.WORLD_SOURCE / "planet_banerjee_cacti.yml"
ART = WORLD.with_name("planet_banerjee_cacti_art.yml")
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetBanerjeeCacti"
RSI = "_RMC14/Structures/Flora/cactus.rsi"
STATES = {f"RMCCacti{i}": f"cacti_{i}" for i in (1, 2, 7, 8, 9, 10, 11, 12)}


def cores(pixels):
    """Fill the tallest continuous opaque rectangles with rounded supporting stems."""
    left, top, right, bottom = extent(pixels)
    free = set(pixels)
    while free:
        # Search for a connected trunk first, then the smaller arms and pads.
        best = None
        heights = [0] * (right-left)
        for y in range(top, bottom):
            for j, x in enumerate(range(left, right)):
                heights[j] = heights[j]+1 if (x,y) in free else 0
            for a in range(len(heights)):
                h = heights[a]
                for b in range(a, len(heights)):
                    h = min(h, heights[b])
                    if h < 2:
                        break
                    candidate = ((b-a+1)*h, h, y+1, left+a, left+b+1)
                    if best is None or candidate > best:
                        best = candidate
        if not best:
            return
        _, h, y, a, b = best
        yield a, y-h, b, y
        free.difference_update((x,v) for x in range(a,b) for v in range(y-h,y))


def parts(image, surface):
    pixels = {(x,y) for x in range(32) for y in range(32) if image.getpixel((x,y))[3] == 255}
    shadow = {(x,y) for x in range(32) for y in range(32) if image.getpixel((x,y))[3] == 35}
    result = []
    for index, stem in enumerate(components(pixels), 1):
        left, top, right, bottom = extent(stem)
        anchor = (16-bottom)/32
        skin = cut(image, stem, (left, top, right, bottom))
        result.append(patch(f"Cactus {index} skin", ((left-16)/32,anchor-.003,0),
                            ((right-16)/32,anchor,(bottom-top)/32),surface(skin),"XZ","#FFFFFF"))
        # At the reference elevation a point projects to (x, y+z). Shorten the
        # rear of each rounded pad by its depth so it stays under the painted tip.
        pads = list(cores(stem))
        if not any(b == bottom for _,_,_,b in pads):
            # A tapered foot can be narrower than the largest rectangle.
            # Overlap the trunk by one source row without filling its corners.
            foot = sorted(x for x,y in stem if y == bottom-1 and (x,y-1) in stem)
            assert foot
            left_foot = foot[0]
            right_foot = left_foot+1
            while right_foot in foot:
                right_foot += 1
            pads.append((left_foot,bottom-2,right_foot,bottom))
        for i, (l,t,r,b) in enumerate(pads, 1):
            depth = min(.125, (r-l)*.78/32, (b-t)*.53/32)
            rgb = image.getpixel(((l+r-1)//2,(t+b-1)//2))[:3]
            result.append(dict(label=f"Cactus {index} pad {i}", shape="CylinderZ",
                min=vec(((l-16)/32,anchor-.002,(bottom-b)/32)),
                max=vec(((r-16)/32,anchor+depth,(bottom-t)/32-depth)),
                color="#"+"".join(f"{c:02X}" for c in rgb)))
    if shadow:
        l,t,r,b = extent(shadow)
        tile = cut(image, shadow, (l,t,r,b))
        for x,y in shadow:
            tile.putpixel((x-l,y-t),(*image.getpixel((x,y))[:3],255))
        panel = patch("Ground shadow", ((l-16)/32,(16-b)/32-.014,.012),
                      ((r-16)/32,(16-t)/32-.014,.014), surface(tile),"XY","#FFFFFF23")
        result.append(dict(panel,singleSided=True))
    return result


def run(check=False):
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert meta["size"] == dict(x=32,y=32)
    source = bm.ROOT / "Resources/Prototypes/_RMC14/Entities/Structures/Flora/cactus.yml"
    definitions = {p["id"]:p for p in yaml.safe_load(source.read_bytes())}
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    models, art, pool = [], [], {}

    def surface(image):
        key = image.size,image.tobytes()
        if key not in pool:
            slot = 26700+len(art)
            assert slot not in used and slot < 26900
            uid = f"CMU3DPlanetBanerjeeCactiSurface{slot}"
            file = FOLDER/(uid+".png")
            emit(file,bm.surfaces.png_bytes(image),check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,
                            texture="/"+file.relative_to(RESOURCES).as_posix()))
            pool[key] = uid
        return pool[key]

    for uid,state in STATES.items():
        assert definitions[uid]["components"] == [dict(type="Sprite",state=state)]
        assert dict(name=state) in meta["states"]
        image = Image.open(folder/(state+".png")).convert("RGBA")
        assert image.size == (32,32) and set(image.getchannel("A").tobytes()) <= {0,35,255}
        models.append(dict(type="cmu3DModel", id="CMU3DPlanet"+uid, label=f"Banerjee cacti {state}",
                           status="draft", sourcePrototypes=[uid], referencePrototype=uid,
                           referenceRsi=RSI, referenceState=state, sourceDirections=1,
                           referenceTint="#FFFFFF", bakedSpriteTint="#FFFFFF",
                           parts=parts(image,surface)))
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(WORLD,yaml.safe_dump(models,sort_keys=False,width=110).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(bm.validate_model(model)),check)
    note = (f"Source {RSI}, states {', '.join(STATES.values())}.\n"
            f"{meta['license']}\n{meta['copyright']}\n"
            "Original colors and silhouettes. Depth and reverse stem surfaces are inferred.\n")
    emit(FOLDER/"LICENSE.txt",note.encode(),check)
    print(len(models),len(art),[len(m["parts"]) for m in models])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    run(parser.parse_args().check)
