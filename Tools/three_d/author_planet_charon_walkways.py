"""Separate the neutral metal of Charon crossings from synchronized lava under glass."""
import argparse
import json
import re
import yaml
from PIL import Image

import build_models as bm
from author_planet_canal_grates import strips
from author_planet_terrain_flora import RESOURCES, emit, patch

ART = bm.WORLD_SOURCE / "planet_charon_walkways_art.yml"
MODELS = bm.WORLD_SOURCE / "planet_charon_walkways.yml"
FOLDER = RESOURCES / "Textures/CMU14/ThreeD/PlanetCharonWalkways"
STATES = {"CatwalkAlt": "catwalk_alt", "CatwalkGlassLattice": "catwalk_glass_lattice",
          "CatwalkGlassLatticeAlt": "catwalk_glass_lattice_alt", "LavaCatwalkAlt": "catwalk"}


def generate(check):
    taken = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f != ART
             for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)", f.read_bytes())}
    lookup, models, surfaces, credits = {}, [], [], {}

    def texture(image):
        key = image.size, image.tobytes()
        if key not in lookup:
            slot = 27224 + len(surfaces)
            if slot in taken or slot >= 27450:
                raise ValueError(f"Unavailable Charon surface {slot}")
            sid = f"CMU3DPlanetCharonWalkwayArt{slot}"
            path = FOLDER / (sid+".png")
            emit(path, bm.surfaces.png_bytes(image), check)
            lookup[key] = sid
            surfaces.append(dict(type="cmu3DSurface", id=sid, atlasIndex=slot,
                                 texture="/" + path.relative_to(RESOURCES).as_posix()))
        return lookup[key]

    for suffix, state in STATES.items():
        proto = "CMUCharonsCrucible" + suffix
        static = suffix == "LavaCatwalkAlt"
        rsi = ("CMU14/Structures/CharonsCrucible/lava_catwalk_alt.rsi" if static
               else "CMU14/Tiles/CharonsCrucible/lava.rsi")
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / "meta.json").read_bytes())
        credits[rsi] = f"{rsi} ({meta['license']})\n{meta['copyright']}\n"
        pose = next(v for v in meta["states"] if v["name"] == state)
        sheet = Image.open(folder / (state + ".png")).convert("RGBA")
        assert sheet.size == ((32, 32) if static else (64, 64))
        frames = [sheet.crop((x,y,x+32,y+32)) for y in range(0,sheet.height,32)
                  for x in range(0,sheet.width,32)]
        mask = Image.new("RGBA",(32,32))
        for y in range(32):
            for x in range(32):
                r,g,b,a = frames[0].getpixel((x,y))
                if r == g == b and a == 255:
                    mask.putpixel((x,y),(255,255,255,255))
                else:
                    assert not static or a == 0
        assert mask.getchannel("A").histogram()[255] == (540 if "Glass" in suffix else 855)
        bars = []
        for rect, _ in strips(mask):
            l,t,r,b = rect
            crop = frames[0].crop(rect)
            assert all(im.crop(rect).tobytes() == crop.tobytes() for im in frames)
            bars.append(patch(f"Grate {len(bars)+1}",(l/32-.5,.5-b/32,.007),
                              (r/32-.5,.5-t/32,.011 if static else .010),
                              texture(crop),"XY","#FFFFFF"))
        model = dict(type="cmu3DModel", id="CMU3DPlanetCharon"+suffix, label="Charon "+state,
                     sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=rsi,
                     referenceState=state, sourceDirections=1, useEntityRotation=True,
                     parts=bars, status="draft")
        if not static:
            assert pose["delays"] == [[2.0]*4]
            poses = []
            for im in frames:
                base = patch("Lava",(-.5,-.5,.001),(.5,.5,.007),texture(im),"XY","#FFFFFF")
                poses.append(dict(parts=[base]+[p.copy() for p in bars]))
            model.update(parts=[p.copy() for p in poses[0]["parts"]], sourceSpriteRotates=True,
                         sourceSpriteOffset="0,0", spriteStates={state:dict(frames=poses,delays=pose["delays"][0])})
        models.append(model)
    emit(ART,yaml.safe_dump(surfaces,sort_keys=False).encode(),check)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(FOLDER/"LICENSE.txt","\n".join(credits.values()).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),len(surfaces),[len(m["parts"])for m in models])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    generate(parser.parse_args().check)
