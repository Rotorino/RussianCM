"""Shape each saved Hunter hide around its original pelt, deck and light overlaps."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from graphlib import TopologicalSorter
import json
import re

import numpy as np
from PIL import Image, ImageColor
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch
from hunter_deck_order import compare
import inventory

PREFIX = "CMUHunterShipPlacedObjStructurePropIceColonyTigerRug"
RSI = "CMU14/HunterShip/obj/structures/props/ice_colony/Tiger_Rugs.rsi"
MODELS = bm.WORLD_SOURCE / "planet_hunter_pelts.yml"
ART = MODELS.with_name("planet_hunter_pelts_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetHunterPelts"


def map_sources():
    counts, maps = Counter(), []
    pattern = rb"(?ms)^- proto: (" + PREFIX.encode() + rb"\w+)\r?\n(.*?)(?=^- proto:|\Z)"
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        for group in re.finditer(pattern,path.read_bytes()):
            assert set(re.findall(rb"(?m)^    - type: (\w+)",group[2])) == {b"Transform"}, path
            counts[group[1].decode()] += group[2].count(b"  - uid: ")
            if path not in maps:
                maps.append(path)
    return counts,maps


def order_heights(models,compare_placed):
    refs = {m["referencePrototype"] for m in models}
    minimum = {ref:np.full((64,64),.003) for ref in refs}
    maximum = {ref:np.full((64,64),np.inf) for ref in refs}
    below = defaultdict(set)

    def constraint(lower,upper,a,b,mask,bottom,top):
        if lower in refs and upper in refs:
            for y,x in zip(*np.nonzero(mask)):
                below[upper,y+b[0].start,x+b[1].start].add((lower,y+a[0].start,x+a[1].start))
        elif lower in refs:
            maximum[lower][a][mask] = np.minimum(maximum[lower][a][mask],top[mask]-.001)
        elif upper in refs:
            minimum[upper][b][mask] = np.maximum(minimum[upper][b][mask],bottom[mask]+.001)

    compare_placed(constraint)
    order = list(TopologicalSorter(below).static_order())
    for ref,y,x in order:
        for p,j,i in below[ref,y,x]:
            minimum[ref][y,x] = max(minimum[ref][y,x],minimum[p][j,i]+.001)
    for ref,y,x in reversed(order):
        for p,j,i in below[ref,y,x]:
            maximum[p][j,i] = min(maximum[p][j,i],maximum[ref][y,x]-.001)
    # Keep the hide level wherever its neighbors allow a continuous surface.
    levels = {ref:np.minimum(maximum[ref],minimum[ref].max()) for ref in refs}
    for ref,y,x in order:
        for p,j,i in below[ref,y,x]:
            levels[ref][y,x] = max(levels[ref][y,x],levels[p][j,i]+.001)
    for ref in refs:
        assert np.all(levels[ref] >= minimum[ref]-1e-8) and np.all(levels[ref] <= maximum[ref]+1e-8),ref
    return levels


def main(check):
    counts,maps = map_sources()
    others = [p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (ART,MODELS)]
    taken = {int(i) for raw in others for i in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    existing = {r.decode() for raw in others for r in re.findall(rb"(?m)^  - ("+PREFIX.encode()+rb"\w+)\r?$",raw)}
    assert counts.keys().isdisjoint(existing)
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    models, textures, frames = [],{},{}
    for ref in sorted(counts):
        sprite = inventory.component_map(resolver.resolve(ref))["Sprite"]
        layer, = sprite["layers"]
        state, tint = layer["state"], layer.get("color","#FFFFFF")
        assert sprite["sprite"]==RSI and sprite["enableOverrideDir"] and sprite["noRot"] and sprite["drawdepth"]=="FloorObjects"
        assert {"name":state,"directions":4} in meta["states"] and meta["size"]=={"x":64,"y":64}
        direction = ("South","North","East","West").index(sprite["overrideDir"])
        sheet = Image.open(folder/(state+".png")).convert("RGBA")
        l,t = direction%(sheet.width//64)*64,direction//(sheet.width//64)*64
        pixels = np.asarray(sheet.crop((l,t,l+64,t+64))).astype(np.uint32)
        paint = ((pixels*ImageColor.getcolor(tint,"RGBA")+127)//255).astype(np.uint8)
        frames[ref] = paint
        textures[ref] = Image.fromarray(paint)
        offset = sprite["offset"]
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+ref,label="Animal pelt",status="draft",
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=RSI,referenceState=state,referenceDirection=direction,
            sourceDirections=4,sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=offset,referenceTint=tint,
            parts=[patch("Hide",(-1,-1,.002),(1,1,.003),ref,"XY","#FFFFFF")]))
    fixed = []
    for family in ("hunter_deck","hunter_lights"):
        for row in inventory.load_yaml((bm.WORLD_SOURCE/f"colony_architecture_{family}.yml").read_bytes()):
            if row["type"]=="cmu3DModel":
                fixed.append(row)
            elif row["type"]=="cmu3DSurface":
                textures[row["id"]] = Image.open(bm.resource_file(row["texture"])).convert("RGBA")
    def compare_placed(callback):
        return compare(fixed+models,resolver,textures,map_paths=maps,on_overlap=callback,canvas=64,
                       source_sizes=dict.fromkeys(counts,64),ordered_refs=counts)
    levels = order_heights(models,compare_placed)
    art, skins = [],{}
    for model in models:
        ref = model["referencePrototype"]
        heights = levels[ref].round(6)
        paint = frames[ref]
        occupied = paint[:,:,3]>0
        parts = []
        for z in np.unique(heights[occupied]):
            image = paint.copy()
            image[heights!=z]=0
            for y in (0,32):
                for x in (0,32):
                    tile = Image.fromarray(image[y:y+32,x:x+32])
                    if not (rect:=tile.getbbox()):
                        continue
                    l,t,r,b = rect
                    crop = tile.crop(rect)
                    key = crop.size,crop.tobytes()
                    if key not in skins:
                        slot = 34500+len(art)
                        assert slot not in taken and slot<=36863
                        uid = f"CMU3DPlanetPeltSurface{slot}"
                        file = TEXTURES/(uid+".png")
                        emit(file,bm.surfaces.png_bytes(crop),check)
                        art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
                        skins[key] = uid
                        textures[uid] = crop
                    parts.append(patch("Hide",((x+l)/32-1,1-(y+b)/32,z-.001),
                        ((x+r)/32-1,1-(y+t)/32,z),skins[key],"XY","#FFFFFF"))
        model["parts"] = parts
        model["spriteStates"] = {model["referenceState"]:dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])}
    samples = Counter()
    def verify(lower,upper,a,b,mask,bottom,top):
        if lower in counts or upper in counts:
            assert np.all(bottom[mask]<top[mask]), (lower,upper)
            samples["pelt" if lower in counts and upper in counts else "deck"] += int(mask.sum())
    compare_placed(verify)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(sum(counts.values()),"placements,",len(art),"source surfaces, ordered overlaps",dict(samples))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
