"""Source-coloured boulders, gravel patches, cave spires, groundcover and vegetation."""
import argparse
from collections import Counter
import json
import math
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
import inventory
from author_planet_terrain_flora import RESOURCES, emit, vec
from planet_botanical_shapes import botanical, cut

MINERAL_RISE = .65
# CMU14 - the fifth source shares three face strips with rock 12.
ROCK_COLORS = {
    "RMCRockColourable1": ("595141", "594141"),
    "RMCRockColourable3": ("595141",),
    "RMCRockColourable4": ("595141",),
    "RMCRockColourable5": ("595141",),
    "RMCRockColourable12": (),
}


def components(points):
    remaining = set(points)
    groups = []
    while remaining:
        root = min(remaining, key=lambda p:(p[1], p[0]))
        remaining.remove(root)
        stack, group = [root], []
        while stack:
            x, y = stack.pop()
            group.append((x,y))
            for dx, dy in ((-1,-1), (0,-1), (1,-1), (-1,0), (1,0), (-1,1), (0,1), (1,1)):
                near = x+dx, y+dy
                if near in remaining:
                    remaining.remove(near)
                    stack.append(near)
        groups.append(group)
    return groups


def extent(group):
    x,y = zip(*group)
    return min(x), min(y), max(x)+1, max(y)+1


def solid(label, low, high, rgb, shape):
    return dict(label=label, min=vec(low), max=vec(high),
                color="#" + "".join(f"{v:02X}" for v in rgb), shape=shape)


def colors(image, points):
    return Counter(image.getpixel(p)[:3] for p in points)


def fit_mineral_solid(part, opaque, strips, center, bottom, rise):
    """Keep an inferred ellipsoid within the painted cross-section and its two faces."""
    from placement import vector
    low, high = [np.array(vector(part[key])) for key in ("min", "max")]
    left, right = low[0]*32+center, high[0]*32+center
    top, base = bottom-high[2]*32/rise, bottom-low[2]*32/rise
    rx, ry = (right-left)/2, (base-top)/2
    cx, cy = (left+right)/2, (top+base)/2
    # The native scene packs a center to 1/1024 tile and a half extent to
    # 1/2048 tile. Include their rounding errors on both projected axes.
    padding = 1/1024
    # Measure clearance to the entire transparent or translucent texel.
    # Its corners can expose a curved solid even when its center is clear.
    pad_x, pad_y = .5 + padding*32, .5 + padding*32/rise
    xs = np.arange(math.floor(left-pad_x), math.ceil(right+pad_x))+.5
    ys = np.arange(math.floor(top-pad_y), math.ceil(base+pad_y))+.5
    holes = [(x,y) for x in xs for y in ys if (math.floor(x),math.floor(y)) not in opaque]
    if holes:
        hx, hy = np.array(holes).T
        def scale(x,y):
            dx = np.maximum(np.abs(hx-x)-pad_x,0)/rx
            dy = np.maximum(np.abs(hy-y)-pad_y,0)/ry
            clearance = np.hypot(dx,dy).min()
            return min(1, (right-x)/rx, (x-left)/rx, (base-y)/ry, (y-top)/ry, clearance-.0001)
        if scale(cx,cy) < .99999:
            candidates = [(cx,cy), *((x,y) for x in xs for y in ys if (math.floor(x),math.floor(y)) in opaque)]
            x,y = max(candidates,key=lambda p: (scale(*p), -math.hypot((p[0]-cx)/rx,(p[1]-cy)/ry)))
            factor = scale(x,y)
            if factor <= 0:
                # A thin cap can overlap the edge of an opaque pixel without
                # enclosing its center. Try the middle of that intersection.
                for ox,oy in sorted(opaque):
                    l,r = max(left,ox),min(right,ox+1)
                    t,b = max(top,oy),min(base,oy+1)
                    if l < r and t < b:
                        px,py = (l+r)/2,(t+b)/2
                        fit = scale(px,py)
                        if fit > factor:
                            x,y,factor = px,py,fit
                if factor <= 0:
                    return None
            low[0],high[0] = (x-rx*factor-center)/32,(x+rx*factor-center)/32
            low[2],high[2] = (bottom-y-ry*factor)*rise/32,(bottom-y+ry*factor)*rise/32
    # The source-facing sides of a strip are flat even where a neighbouring
    # strip is deeper. A curved surface reaching past either side hides its ink.
    reaches = [reach for l,r,reach in strips if l < high[0]-1e-7 and r > low[0]+1e-7]
    if not reaches:
        return None
    front,back = max(v[0] for v in reaches)+2*padding,min(v[1] for v in reaches)-2*padding
    low[1],high[1] = max(low[1],front),min(high[1],back)
    if low[1] >= high[1]:
        return None
    return {**part, "min":vec(low), "max":vec(high)}


def mineral_strips(group):
    """Yield the source columns wrapped around one connected mineral."""
    x0, _, x1, _ = extent(group)
    step = max(3, math.ceil((x1-x0)/7))
    for x in range(x0, x1, step):
        chunk = [p for p in group if x <= p[0] < x+step]
        if chunk:
            yield x-x0, chunk, extent(chunk)


def mineral(image, offset, spire, surface):
    """Wrap actual source facets around a solid rock, preserving its separate stones."""
    w,h=image.size
    points=[(x,y) for y in range(h) for x in range(w) if image.getpixel((x,y))[3]]
    parts=[]
    for index,group in enumerate(components(points),start=1):
        x0,y0,x1,y1=extent(group)
        width=(x1-x0)/32
        height=(y1-y0)/32*(.98 if spire else MINERAL_RISE)
        depth=max(.025,(y1-y0)/32*(.32 if spire else .72))
        cx=((x1+x0)/2-w/2)/32+offset[0]
        cy=(h/2-(y1-.5))/32+offset[1]+depth/2
        base=colors(image,group).most_common(1)[0][0]
        first=len(parts)
        strips=[]
        # Cluster backing stays under the original outline. Narrow spires need a
        # narrower body and their separate peaks remain in the face projection.
        scale=.64 if spire else .88
        parts.append(solid(f"mineral {index} body",(cx-width*scale/2,cy-depth/2,0),
                           (cx+width*scale/2,cy+depth/2,height*.80),base,"Ellipsoid"))
        # Parallel strips wrap the two exposed faces around the rounded section.
        # The source's bright facets and fractures remain contiguous in front view.
        for column,chunk,rect in mineral_strips(group):
            l,t,r,b=rect
            tex=surface(cut(image,chunk,rect))
            lateral=((l+r)/2-(x0+x1)/2)/(x1-x0)
            reach=depth*.50*math.sqrt(max(.06,1-4*lateral*lateral))
            left,right=(l-w/2)/32+offset[0],(r-w/2)/32+offset[0]
            strips.append((left,right,(cy-reach,cy+reach)))
            low,high=height*(y1-b)/(y1-y0),height*(y1-t)/(y1-y0)
            # Keep positive, continuous volume between the two textured faces.
            # The source side walls are only as wide as their traced mineral veins.
            parts.append(dict(label=f"mineral {index} face {column}",min=vec((left,cy-reach,low)),
                              max=vec((right,cy+reach,high)),color="#FFFFFF",surface=tex,surfaceAxis="XZ"))
        if not spire and len(group)>12:
            # A dome of thin overlapping source-coloured exposed facets breaks up
            # the top outline; all feet penetrate the underlying mineral body.
            chips=[]
            for color,count in colors(image,group).most_common(7):
                if color!=base:
                    chips.extend((g,color) for g in components(p for p in group if image.getpixel(p)[:3]==color)
                                 if len(g)>1)
            for j,(g,color) in enumerate(sorted(chips,key=lambda v:-len(v[0]))[:4]):
                l,t,r,b=extent(g)
                px=((l+r)/2-(x0+x1)/2)/(x1-x0)
                py=((t+b)/2-(y0+y1)/2)/(y1-y0)
                xx,yy=cx+px*width*.7,cy-py*depth*.7
                sx=min((r-l)/32*.65,width*.30)
                sy=min((b-t)/(y1-y0)*depth*.7,depth*.34)
                parts.append(solid(f"mineral {index} cap facet {j+1}",
                    (xx-sx/2,yy-sy/2,height*.63),(xx+sx/2,yy+sy/2,height*.94),color,"Ellipsoid"))
        opaque={p for p in group if image.getpixel(p)[3]==255}
        fitted=[]
        for part in parts[first:]:
            if part.get("shape") == "Ellipsoid":
                part=fit_mineral_solid(part,opaque,strips,w/2-offset[0]*32,y1,height*32/(y1-y0))
            if part is not None:
                fitted.append(part)
        parts[first:]=fitted
    return parts


FAMILIES = {
    "minerals": r"(?:RMCRock(?:Colourable\d+|Indistructable|Smart|\d+)?|RMCBoulder(?:Wide|Large\d*|\d+)|Flora(?:RockSolid|GreyStalagmite)|DecorStalagmite\d+)",
    "groundcover": r"(?:RMCGrassDesert(?:Heavy)?\d*|RMCTyrargo(?:Stick|Trunk)\d+)",
    "shrubs": r"(?:RMC(?:AlienBush\d+|[Bb]ush\w+|Flowers\w+|Cactus\d*)|(?:Stalky|Ferny)Bush\d+)",
    "trees": r"(?:RMC(?:AlienTree\d+|FloraTree(?:Snow|Tyrargo(?:Bald)?|Palm|Conifer)\d+|FloraTreeStump(?:Conifer)?|TreeJoshua\d*)|BonsaiTree\d+|FloraTree(?:Conifer|Snow)|ShadowTree)",
    "planters": r"(?:CM)?PottedPlant\d+",
    "specimens": r"(?:RMCAtmosTree|PottedPlantBioluminscent)",
    "vases": r"RMCFlowerVase(?:Blue)?",
}
FIRST_SLOTS = {"minerals":30000,"groundcover":21000,"shrubs":22400,"trees":24600,"planters":28200,"specimens":32500,"vases":33700}


def belongs(uid, family):
    return bool(re.fullmatch(FAMILIES[family],uid))


def placed():
    ids = set()
    for path in (RESOURCES / "Maps").rglob("*.yml"):
        ids.update(x.decode().strip().strip('"') for x in re.findall(rb"(?m)^- proto: ([^\n]+)",path.read_bytes()))
    return ids


def spawner_outputs(uid,comps,tables):
    """Resolve both spawner components when a marker inherits an entity table."""
    found=set()
    random=comps.get("RandomSpawner",{})
    found.update(random.get("prototypes",[]))
    found.update(random.get("rarePrototypes",[]))
    def visit(value,seen):
        if not isinstance(value,dict):
            return
        if child:=value.get("id"):
            found.add(child)
        table=value.get("tableId")
        if table and table not in seen:
            visit(tables[table]["table"],seen|{table})
        for child in value.get("children",[]):
            visit(child,seen)
    visit(comps.get("EntityTableSpawner",{}).get("table"),set())
    return found


def run(family, resolver, ids, bindings, check, spawned=()):
    path = bm.WORLD_SOURCE / f"planet_{family}.yml"
    models, credits, poses, art, cache = [], set(), {}, [], {}
    art_path=path.with_name(f"planet_{family}_art.yml")
    used={int(i) for f in bm.WORLD_SOURCE.glob("*.yml") if f != art_path
          for i in re.findall(rb"(?m)^  atlasIndex: (\d+)",f.read_bytes())}
    # CMU14 - preserve saved mineral colors.
    pending = {}
    def surface(image):
        key=(image.size,image.tobytes())
        if key not in cache:
            slot=FIRST_SLOTS[family]+len(art)
            assert slot not in used and slot<=36863,(family,slot)
            asset=f"CMU3DPlanet{family.capitalize()}Surface{slot}"
            file=RESOURCES / "Textures/CMU14/ThreeD" / ("Planet"+family.capitalize()) / (asset+".png")
            # CMU14 - preserve saved mineral colors.
            # CMU14 prior: emit(file,bm.surfaces.png_bytes(image),check)
            pending[file] = image
            art.append(dict(type="cmu3DSurface",id=asset,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            cache[key]=asset
        return cache[key]
    for uid in [*sorted(ids), *sorted(set(spawned)-set(ids))]:
        if not belongs(uid,family) or uid in bindings:
            continue
        comps = inventory.component_map(resolver.resolve(uid))
        sprite = comps["Sprite"]
        rsi = sprite["sprite"]
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/"meta.json").read_text(encoding="utf8"))
        credits.add(f"{rsi} ({meta['license']})\n{meta['copyright']}")
        choices = comps.get("RandomSprite",{}).get("available")
        if choices:
            choice, = choices
            layer, = choice
            states = list(choice[layer])
            assert all(value=="" for value in choice[layer].values())
        else:
            layer = None
            states = [sprite.get("state") or sprite["layers"][0]["state"]]
        for state in states:
            spec = next(s for s in meta["states"] if s["name"]==state)
            assert spec.get("directions",1)==1,(uid,state)
            delays=spec.get("delays",[[1.]])[0]
            tint=sprite.get("color","#FFFFFF").upper()
            offset=tuple(float(v) for v in sprite.get("offset","0,0").split(","))
            key=(rsi,state,tint,offset,layer)
            if key in poses:
                poses[key]["randomSpritePrototypes" if layer else "sourcePrototypes"].append(uid)
                continue
            sheet=Image.open(folder/(state+".png")).convert("RGBA")
            w,h=meta["size"]["x"],meta["size"]["y"]
            assert sheet.width%w==0 and sheet.height%h==0
            rgb = bytes.fromhex(tint[1:])[:3]
            frames=[]
            for index in range(len(delays)):
                x,y=index%(sheet.width//w)*w,index//(sheet.width//w)*h
                assert y+h<=sheet.height
                data=np.array(sheet.crop((x,y,x+w,y+h)))
                data[:,:,:3]=np.rint(data[:,:,:3]*np.array(list(rgb),dtype=float)/255).astype(np.uint8)
                colored=Image.fromarray(data)
                parts=(mineral(colored,offset,"stalagmite" in uid.lower(),surface) if family=="minerals"
                       else botanical(colored,offset,uid,surface,components,extent))
                frames.append(dict(parts=parts))
            model=dict(type="cmu3DModel",id="CMU3DPlanet"+uid+(state if layer else ""),
                       label=uid+" "+state,status="draft",sourcePrototypes=[] if layer else [uid],
                       referencePrototype=uid,referenceRsi=rsi,referenceState=state,sourceDirections=1,
                       referenceTint=tint,bakedSpriteTint=tint,parts=frames[0]["parts"])
            # These prototypes have per-instance Sprite offsets or states on saved maps.
            if len(frames)>1 or family=="vases" or uid in {"RMCTreeJoshua","RMCCactus","RMCBoulderWide","RMCBoulderLarge","RMCBoulderLarge1"}:
                from copy import deepcopy
                assert not layer and tint in ("#FFFFFF","#FFFFFFFF")
                model.update(spriteStates={state:dict(frames=deepcopy(frames),delays=delays)},
                             sourceSpriteOffset=",".join(map(str,offset)),sourceSpriteRotates=not sprite.get("noRot",False))
            if layer:
                model.update(randomSpritePrototypes=[uid],randomSpriteLayer=layer)
            if family=="vases":
                model.update(placement="surface",useEntityRotation=True)
            models.append(model)
            poses[key]=model
    # CMU14 - preserve saved mineral colors.
    if family == "minerals":
        # Keep the original strip IDs and relief. Use the uncolored source
        # for the shared faces and bake each solid facet from the chosen tint.
        from copy import deepcopy
        neutral = {}
        for model in list(models):
            proto = model["referencePrototype"]
            if proto not in ROCK_COLORS:
                continue
            with Image.open(bm.resource_file(model["referenceRsi"])/(model["referenceState"]+".png")) as source:
                source = source.convert("RGBA")
            def faces(image):
                ids = iter(p["surface"] for p in model["parts"] if "surface" in p)
                def reuse(strip):
                    key = next(ids)
                    if image is source:
                        previous = neutral.setdefault(key,strip)
                        assert previous.size == strip.size and previous.tobytes() == strip.tobytes()
                    return key
                return mineral(image,(0,0),False,reuse)
            original = faces(source)
            for part in model["parts"]:
                if part.get("surface"):
                    part["color"] = model["referenceTint"][:7]
            for rgb in ROCK_COLORS[proto]:
                pose = deepcopy(model)
                tint = "#"+rgb
                pose.update(id=model["id"]+"Tint"+rgb, label=model["label"]+" "+tint,
                            sourcePrototypes=[], referenceTint=tint+"FF", bakedSpriteTint=tint+"FF")
                pixels = np.array(source)
                pixels[:,:,:3] = np.rint(pixels[:,:,:3]*np.array(list(bytes.fromhex(rgb)),float)/255)
                colored = faces(Image.fromarray(pixels))
                for dest,raw,paint in zip(pose["parts"],original,colored,strict=True):
                    assert dest["label"] == raw["label"] == paint["label"]
                    dest["color"] = tint if dest.get("surface") else paint["color"]
                models.append(pose)
        for row in art:
            if row["id"] in neutral:
                pending[RESOURCES/row["texture"].lstrip("/")] = neutral[row["id"]]
    # Append extra-state surfaces after the default poses to keep allocated indices stable.
    for model in models:
        if model["referencePrototype"] == "RMCCactus":
            name = "cacti_10"
            folder = bm.resource_file(model["referenceRsi"])
            img = Image.open(folder / (name + ".png")).convert("RGBA")
            assert img.size == (32, 32)
            offset = tuple(map(float, model["sourceSpriteOffset"].split(",")))
            parts = botanical(img, offset, "RMCCactus", surface, components, extent)
            model["spriteStates"][name] = dict(frames=[dict(parts=parts)], delays=[1.])
    # CMU14 - preserve saved mineral colors.
    for file, image in pending.items():
        emit(file,bm.surfaces.png_bytes(image),check)
    if art:
        emit(art_path,yaml.safe_dump(art,sort_keys=False).encode(),check)
        bm.surfaces.load_surfaces.cache_clear()
    emit(path,yaml.safe_dump(models,sort_keys=False,width=110).encode(),check)
    for model in models:
        checked=bm.validate_model(model)
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(checked),check)
    note=(f"# Planetary {family}\n\nSource pixels supply the visible dimensions, colours and separated masses. "
          "Depth and hidden construction are inferred.\n\n"+"\n\n".join(sorted(credits))+"\n")
    emit(bm.OUTPUT/("SOURCES_PLANET_"+family.upper()+".md"),note.encode(),check)
    print(f"{family}: {len(models)} source-state assemblies, {len(credits)} RSI sources",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--family",nargs="+",choices=list(FAMILIES),default=["minerals"])
    args=parser.parse_args()
    kinds,_,_=inventory.load_prototypes(bm.ROOT)
    ids=placed()
    resolver=inventory.Resolver(kinds["entity"])
    spawned=set()
    for uid in ids:
        if uid in kinds["entity"] and re.search(r"Random.*(?:Tree|Plant)|(?:Tree|Plant).*Random",uid):
            spawned.update(spawner_outputs(uid,inventory.component_map(resolver.resolve(uid)),kinds["entityTable"]))
    for family in args.family:
        bindings=set()
        for m in kinds["cmu3DModel"].values():
            if not m["_source"].endswith(f"/planet_{family}.yml"):
                bindings.update(m.get("sourcePrototypes",[]))
                bindings.update(m.get("randomSpritePrototypes",[]))
        run(family,resolver,ids,bindings,args.check,spawned)


if __name__ == "__main__":
    main()
