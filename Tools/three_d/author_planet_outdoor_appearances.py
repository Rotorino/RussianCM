"""Author portable liquid corner animations, fog reference cards and the saved spiderling footprint."""
import argparse
from copy import deepcopy
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch
from layout import corner_states
from planet_outdoor_appearance import FLORA_DECALS, liquid_frames, SPIDERLING

OUTPUT = bm.WORLD_SOURCE / "planet_outdoor_appearances.yml"
ART = OUTPUT.with_name("planet_outdoor_appearances_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetOutdoorAppearances"
RECTS = ((16,16,32,32), (0,0,16,16), (16,0,32,16), (0,16,16,32))
DIRECTIONS = (0,2,1,3)


def main(check):
    occupied = {int(n) for f in bm.WORLD_SOURCE.glob("*.yml") if f != ART
                for n in re.findall(rb"(?m)^  atlasIndex: (\d+)", f.read_bytes())}
    models, art, images, cache, credits = [], [], {}, {}, []

    def source(rsi):
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / "meta.json").read_text(encoding="utf8"))
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}")
        return folder, {s["name"]:s for s in meta["states"]}

    def surface(img):
        key = (img.size, img.tobytes())
        if key in cache:
            return cache[key]
        index = 33100 + len(art)
        assert index not in occupied and index <= 36863 and img.getbbox()
        uid = f"CMU3DPlanetOutdoorSurface{index}"
        file = TEXTURES / (uid + ".png")
        emit(file, bm.surfaces.png_bytes(img), check)
        art.append(dict(type="cmu3DSurface", id=uid, atlasIndex=index, texture="/"+file.relative_to(RESOURCES).as_posix()))
        images[uid] = img
        cache[key] = uid
        return uid

    def frame(sheet, index):
        cols = sheet.width // 32
        x, y = index % cols * 32, index // cols * 32
        assert y + 32 <= sheet.height
        return sheet.crop((x, y, x+32, y+32))

    for uid, material in (("FloorLavaEntity","lava"), ("FloorWaterEntity","water")):
        rsi = f"Tiles/TileEntities/liquid-{material}.rsi"
        folder, states = source(rsi)
        tables = [[] for _ in range(4)]
        originals = {}
        delays = states["water0"]["delays"][0]
        for state in range(8):
            name = f"water{state}"
            assert states[name]["directions"] == 4 and states[name]["delays"] == [delays]*4 and len(delays)==4
            sheet = Image.open(folder / (name + ".png")).convert("RGBA")
            for direction, rect in enumerate(RECTS):
                for t, table in enumerate(tables):
                    img = frame(sheet,direction*4+t)
                    originals[state,direction,t] = img
                    table.append(surface(img.crop(rect)))
        parts = []
        for d in DIRECTIONS:
            l,t,r,b = RECTS[d]
            parts.append(patch(f"{material} corner {d}", (l/32-.5,.5-b/32,.01),(r/32-.5,.5-t/32,.011),
                               tables[0][d], "XY", "#FFFFFF"))
        model = dict(type="cmu3DModel", id="CMU3DPlanet"+uid, label=uid, status="draft",
                     sourcePrototypes=[uid], referencePrototype=uid, referenceRsi=rsi,
                     referenceState="water0", parts=parts, cornerSurfaces=tables[0],
                     liquidCornerFrames=tables[1:], liquidFrameDelays=delays)
        for mask in range(256):
            for t, pose in enumerate(liquid_frames(model,mask)):
                expected, actual = Image.new("RGBA",(32,32)), Image.new("RGBA",(32,32))
                for state,d,part in zip(corner_states(mask),DIRECTIONS,pose):
                    expected.alpha_composite(originals[state,d,t])
                    actual.alpha_composite(images[part["surface"]], RECTS[d][:2])
                assert actual.tobytes()==expected.tobytes(), (uid,mask,t)
        models.append(model)

    rsi = "_RMC14/Effects/fog.rsi"
    folder, states = source(rsi)
    ids = ["CMU3DPlanetSmoke"+d for d in ("South","North","East","West")]
    sheet = Image.open(folder / "smoke.png").convert("RGBA")
    for direction, uid in enumerate(ids):
        frames = [dict(parts=[patch("smoke reference plane",(-.5,-.001,0),(.5,.001,1),
                                    surface(frame(sheet,direction*4+t)),"XZ","#FFFFFF")]) for t in range(4)]
        models.append(dict(type="cmu3DModel", id=uid, label="Smoke source "+str(direction), status="draft",
                           referencePrototype="RMCFogWallPermanent", sourcePrototypes=[], referenceRsi=rsi,
                           referenceState="smoke", referenceDirection=direction, sourceDirections=4,
                           sourceSpriteOffset="0,0", sourceSpriteRotates=True, directionalModels=ids,
                           parts=deepcopy(frames[0]["parts"]), spriteStates={"smoke":dict(frames=frames,
                           delays=states["smoke"]["delays"][direction])}))
    rsi = "_RMC14/Effects/effects.rsi"
    folder, states = source(rsi)
    assert states["spiderling"].get("directions",1)==1
    img = Image.open(folder / "spiderling.png").convert("RGBA")
    assert img.size==(32,32)
    models.append(dict(type="cmu3DModel", id=SPIDERLING,label="Saved spiderling",status="draft",
                       referencePrototype="SpiderWeb",sourcePrototypes=[],referenceRsi=rsi,referenceState="spiderling",
                       referenceTint="#FFFFFFDD",bakedSpriteTint="#FFFFFFDD",
                       parts=[patch("spiderling footprint",(-.5,-.5,.012),(.5,.5,.013),surface(img),"XY","#FFFFFFDD")]))
    rsi = "Tiles/TileEntities/chasm.rsi"
    folder, states = source(rsi)
    slots, originals = [], {}
    for state in range(8):
        name = f"chasm_{state}"
        assert states[name]["directions"] == 4 and "delays" not in states[name]
        sheet = Image.open(folder / (name + ".png")).convert("RGBA")
        for d, rect in enumerate(RECTS):
            originals[state,d] = frame(sheet,d)
            slots.append(surface(originals[state,d].crop(rect)))
    parts = []
    for d in DIRECTIONS:
        l,t,r,b = RECTS[d]
        parts.append(patch(f"chasm rim {d}",(l/32-.5,.5-b/32,.01),(r/32-.5,.5-t/32,.011),slots[d],"XY","#FFFFFF"))
    chasm = dict(type="cmu3DModel", id="CMU3DPlanetChasm", label="Source chasm rim", status="draft",
                 sourcePrototypes=["FloorChasmEntity"],referencePrototype="FloorChasmEntity",referenceRsi=rsi,
                 referenceState="full",parts=parts,cornerSurfaces=slots)
    from layout import corner_parts
    for mask in range(256):
        expected, actual = Image.new("RGBA",(32,32)), Image.new("RGBA",(32,32))
        for state,d,part in zip(corner_states(mask),DIRECTIONS,corner_parts(chasm,mask)):
            expected.alpha_composite(originals[state,d])
            actual.alpha_composite(images[part["surface"]],RECTS[d][:2])
        assert expected.tobytes()==actual.tobytes(), mask
    models.append(chasm)
    from inventory import load_yaml
    decals = load_yaml((bm.ROOT / "Resources/Prototypes/Decals/flora.yml").read_text(encoding="utf8"))
    folders = {}
    for decal in sorted((d for d in decals if d["id"] in FLORA_DECALS), key=lambda d: d["id"]):
        uid = decal["id"]
        rsi, state = decal["sprite"]["sprite"], decal["sprite"]["state"]
        if rsi not in folders:
            folders[rsi] = source(rsi)
        folder, states = folders[rsi]
        img = Image.open(folder / (state + ".png")).convert("RGBA")
        assert img.size == (32,32) and decal["snapCardinals"] and "delays" not in states[state]
        marker = "DecalSpawnerFlowers" if uid.startswith("Flowers") else "DecalSpawnerGrassAB"
        models.append(dict(type="cmu3DModel", id="CMU3DPlanetDecal"+uid, label=uid,
            status="draft", sourcePrototypes=[], referencePrototype=marker, referenceRsi=rsi, referenceState=state,
            parts=[patch("flora decal",(-.5,-.5,.015),(.5,.5,.016),surface(img),"XY","#FFFFFF")]))
    assert len(models) == 8 + len(FLORA_DECALS)
    emit(ART, yaml.safe_dump(art,sort_keys=False).encode(), check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(OUTPUT, yaml.safe_dump(models,sort_keys=False).encode(), check)
    for model in models:
        checked=bm.validate_model(model)
        emit(bm.OUTPUT/(model["id"]+".glb"), bm.glb_bytes(checked), check)
    emit(TEXTURES/"LICENSE.txt", ("\n\n".join(credits)+"\n").encode(), check)
    print(f"{len(models)} appearances, {len(art)} unique surfaces, 2048 liquid and 256 chasm mask/frame matches")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
