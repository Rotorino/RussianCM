"""Author Charon's carved masonry and broken stone pillars from their original RSI poses."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, GLB_STAGE, emit, patch, vec
from author_planet_landing_signs import rectangles
from planet_placed_glb_check import placed_meshes

MODELS = bm.WORLD_SOURCE / "planet_temple_ruins.yml"
ART = MODELS.with_name("planet_temple_ruins_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetTempleRuins"
PREFIX = "CMUCharonsCruciblePropEngineerRuins"
BASE = "CMU14/Structures/CharonsCrucible/"
MASONRY = BASE+"engineerruin.rsi"
FALLEN = BASE+"engineerpillar_fallen.rsi"
SPECS = [
    ("CollapsedWall", MASONRY, "engineer_collapsed_wall"),
    ("CollapsedWallSmooth4", MASONRY, "engineer_collapsed_wall_smooth_4"),
    *(("CollapsedWallDecoWall"+suffix,MASONRY,"engineer_stone_deco_"+str(n))
      for suffix,n in zip(("", "1","2","3","5","6"),(1,2,3,4,6,7))),
    ("PillarsShort", BASE+"engineerpillar.rsi","pillar_short"),
    ("PillarsFallenDamaged", FALLEN,"pillar_damage"),
    ("PillarsFallen", FALLEN,"pillar_fallen"),
    ("PillarsFallenLong", FALLEN,"pillar_fallen_long"),
    ("PillarsFallenMiddle", FALLEN,"pillar_fallen_middle"),
]


def solid(label,lo,hi,color):
    return dict(label=label,min=vec(lo),max=vec(hi),color=color)


def stone_color(pixels):
    return "#"+bytes(np.median(pixels.reshape(-1,4)[:,:3],axis=0).astype(np.uint8)).hex().upper()


def upright(image,register):
    # Cap, shaft and base follow the opaque profile. A return of depth d
    # projects d pixels north, so leave the jagged broken head open.
    a = np.asarray(image)
    h = image.height
    mask = a[:,:,3]>0
    parts = []
    for label,t,b,depth in (("Broken shaft",0,h-14,10),("Plinth",h-14,h,15)):
        keep = mask.copy()
        for d in range(1,depth+1):
            keep[d:] &= mask[:-d]
        keep[:max(t,depth)] = False
        keep[b:] = False
        for x,y,r,end in rectangles(keep):
            parts.append(solid(label,((x-16)/32,.001,(h-end)/32),
                               ((r-16)/32,depth/32,(h-y)/32),stone_color(a[y:end,x:r])))
    l,t,r,b = image.getbbox()
    assert b==h and r==32
    parts.append(patch("Relief",((l-16)/32,0,0),((r-16)/32,.001,(h-t)/32),
                       register(image.crop((l,t,r,b))),"XZ","#FFFFFF"))
    return parts


def fallen(image,register):
    # The authored half-tile offset rotates with the whole 64px frame.
    # Keep it in local geometry so a quarter turn moves the broken end too.
    a = np.asarray(image)
    l,t,r,b = image.getbbox()
    rows,cols = np.indices(a.shape[:2])
    dist = np.minimum(rows-t,b-1-rows) if r-l>b-t else np.minimum(cols-l,r-1-cols)
    parts = []
    for start,end,height in ((0,3,.32),(3,6,.51),(6,10,.63),(10,64,.68)):
        for x,y,right,bottom in rectangles((a[:,:,3]>0)&(dist>=start)&(dist<end)):
            lo,hi = ((x-16)/32,(48-bottom)/32),((right-16)/32,(48-y)/32)
            crop = image.crop((x,y,right,bottom))
            parts.append(solid("Rounded shaft",(*lo,0),(*hi,height-.006),stone_color(np.asarray(crop))))
            parts.append(patch("Carved surface",(*lo,height-.006),(*hi,height),register(crop),"XY","#FFFFFF"))
    return parts


def masonry(image,register,broken):
    # A square footprint keeps all four faces flush with the adjacent blocks.
    # Slabs taper at the joints. Reuse the chipped stone above the original
    # base course for the vertical faces rather than stretching the whole cap.
    assert image.getchannel("A").getextrema()==(255,255)
    parts = []
    height = 1.28 if broken else 1.72
    for label,z0,z1,extent,band in (("Foot",0,.2,.5,(0,26,32,32)),
                                      ("Carving",.2,height-.18,.476,(0,0,32,26)),
                                      ("Rim",height-.18,height-.012,.5,(0,0,32,6))):
        crop = image.crop(band)
        span = extent-.008
        parts.append(solid(label+" core",(-span,-span,z0),(span,span,z1),stone_color(np.asarray(crop))))
        face = register(crop)
        for sign in (-1,1):
            l,r = (-extent,-span) if sign<0 else (span,extent)
            parts.append(patch(label+" horizontal",(-extent,l,z0),(extent,r,z1),face,"XZ","#FFFFFF"))
            parts.append(patch(label+" vertical",(l,-span,z0),(r,span,z1),face,"YZ","#FFFFFF"))
    parts.append(patch("Crown",(-.5,-.5,height-.012),(.5,.5,height),register(image),"XY","#FFFFFF"))
    return parts


def leaning(sheet,register):
    # The north-facing shaft crosses a stump at its western end. Wrap the
    # broken end in front of the stump, with a deep barrel and a stone
    # bearing on the eastern half. Keep every return inside the painted art.
    image = sheet.transpose(Image.Transpose.ROTATE_180)
    a = np.asarray(image)
    mask = a[:,:,3]>0
    parts = []
    for start,end,depth in ((0,32,1),(32,64,9)):
        keep = mask.copy()
        for distance in range(1,depth+1):
            keep[distance:] &= mask[:-distance]
        keep[:depth] = False
        keep[:,:start] = False
        keep[:,end:] = False
        for l,t,r,b in rectangles(keep):
            parts.append(solid("Bearing" if start else "Broken end",
                               ((l-48)/32,.001,(34-b)/32),((r-48)/32,depth/32,(34-t)/32),
                               stone_color(a[t:b,l:r])))
    parts.append(solid("Plinth",(-.375,5/32,0),(.375,9/32,5/32),stone_color(a[25:29,36:60])))
    l,t,r,b = image.getbbox()
    parts.append(patch("Fallen relief",((l-48)/32,0,(34-b)/32),((r-48)/32,.001,(34-t)/32),
                       register(image.crop((l,t,r,b))),"XZ","#FFFFFF"))
    return image,parts


def build(check):
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f!=ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    models,art,credits,refs,cache = [],[],{}, {},{}
    def register(image):
        key = image.size,image.tobytes()
        if key not in cache:
            slot = 28378+len(art)
            assert slot not in used and slot<29000,slot
            surface = f"CMU3DPlanetRuinStone{slot}"
            path = DIR/(surface+".png")
            emit(path,bm.surfaces.png_bytes(image),check)
            art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,
                            texture="/"+path.relative_to(RESOURCES).as_posix()))
            cache[key] = surface
        return cache[key]
    for suffix,rsi,state in SPECS:
        proto = PREFIX+suffix
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/"meta.json").read_bytes())
        credits[rsi] = f"{rsi} ({meta['license']})\n{meta['copyright']}\n"
        count = next(s for s in meta["states"] if s["name"]==state).get("directions",1)
        assert count==(4 if state.startswith("engineer_collapsed") else 1)
        sheet = Image.open(folder/(state+".png")).convert("RGBA")
        w,h = meta["size"]["x"],meta["size"]["y"]
        ids = ["CMU3DPlanetRuins"+suffix+"Pose"+str(i) for i in range(count)]
        for i,uid in enumerate(ids):
            x,y = i%(sheet.width//w)*w,i//(sheet.width//w)*h
            image = sheet.crop((x,y,x+w,y+h))
            assert set(np.unique(np.asarray(image)[:,:,3]))<={0,255}
            rotating = state.startswith("pillar_fallen")
            standing = state in ("pillar_short","pillar_damage")
            parts = upright(image,register) if standing else fallen(image,register) if rotating else masonry(image,register,count==4)
            model = dict(type="cmu3DModel",id=uid,label=state.replace("_"," ")+f" {i}",status="draft",
                         sourcePrototypes=[] if i else [proto],referencePrototype=proto,referenceRsi=rsi,
                         referenceState=state,sourceDirections=count,referenceDirection=i,parts=parts)
            if count>1:
                model["directionalModels"] = ids
            if rotating:
                model["useEntityRotation"] = True
            else:
                model["sourcePinnedFacing"] = True
            if standing:
                model["groundOffset"] = "0,-0.5"
            models.append(model)
            refs[uid] = image,rotating,standing
        if state=="pillar_fallen_long":
            image,parts = leaning(sheet,register)
            uid = "CMU3DPlanetRuinsLeaningShaft"
            models.append(dict(type="cmu3DModel",id=uid,label="Broken shaft against stump",status="draft",
                               sourcePrototypes=[],referencePrototype=proto,referenceRsi=rsi,referenceState=state,
                               sourceDirections=1,referenceDirection=0,sourcePinnedFacing=True,
                               groundOffset="0,-0.5625",parts=parts))
            refs[uid] = image,False,True
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(DIR/"LICENSE.txt","\n".join(credits.values()).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        uid = model["id"]
        path = GLB_STAGE/(uid+".glb")
        emit(path,bm.glb_bytes(model),check)
        im,rotating,standing = refs[uid]
        y,x = np.indices((im.height,im.width))
        base = im.height if standing else 48 if rotating else 16
        rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()+.5-base)/32))
        if uid=="CMU3DPlanetRuinsLeaningShaft":
            rays = np.column_stack(((x.ravel()-47.5)/32,(y.ravel()+.5-34)/32))
        roots,trace = placed_meshes(path,standalone=True)
        depth,c = trace(roots[None],rays,oblique=standing)
        ref = np.asarray(im).reshape(-1,4)
        hit = np.isfinite(depth)
        assert np.array_equal(hit,ref[:,3]>0) and np.array_equal(c[hit],ref[hit]),uid
    print(len(models),len(art),sum(len(m["parts"]) for m in models))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
