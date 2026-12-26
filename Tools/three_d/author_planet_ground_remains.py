"""Model the mapped ash piles and decorative parasite remains from their RSI states."""
import argparse
from copy import deepcopy
import json
import math
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, emit, patch, vec
from placement import vector
from planet_placed_glb_check import placed_meshes

MODELS = bm.WORLD_SOURCE/"planet_ground_remains.yml"
ART = MODELS.with_name("planet_ground_remains_art.yml")
TEXTURES = RESOURCES/"Textures/CMU14/ThreeD/PlanetGroundRemains"
SOURCES = {"Ash":("Objects/Materials/materials.rsi","ash"),
           "RMCParasiteProp":("_RMC14/Mobs/Xenonids/Parasite/parasite.rsi","impregnated")}


def relief(proto, x, top, bottom):
    # Isolated grains and narrow digit tips lie at floor height. The thickest
    # parts of the two silhouettes are the ash heap and the folded abdomen.
    if proto=="Ash":
        height = min(3,(bottom-top)//2,max(0,5-abs(x-16)))
        label = "Ash heap" if height else "Loose ash"
    else:
        abdomen = 17<=top and 5<=x<=23
        height = min(4 if abdomen else 2,(bottom-top)//3)
        label = "Folded body" if abdomen else "Curled appendage"
    return min(height,bottom-top-1),label


def metal_wall_pose(model, source, surface):
    """Wrap the LV624 footprint across the panel, plinth and floor at its saved offset."""
    wall = next(m for m in yaml.safe_load((bm.WORLD_SOURCE/"colony_architecture_walls.yml").read_bytes())
                if m["id"] == "CMU3DMetalStructuralWall")
    faces = {p["label"]: (vector(p["min"]), vector(p["max"])) for p in wall["parts"]}
    # Difference between saved origins 21394 and 7872 in the wall's local axes.
    dx, dy = .67651, .26151
    panel_x = faces["east panel"][1][0] - dx
    foot_x = faces["east foot"][1][0] - dx
    south = faces["south panel"][0][1] - dy - .0005
    plinth = faces["east foot"][1][2] + .0005
    parts = []
    for p in model["parts"]:
        low, high = vector(p["min"]), vector(p["max"])
        # A point on the stock-view ray retains north + height.
        crown = p["surfaceAxis"] == "XY"
        bottom = low[1] + (high[2] if crown else low[2])
        top = (high[1] if crown else low[1]) + high[2]
        left, right = low[0], high[0]
        if left < panel_x:
            parts.append(patch("South panel", (left,south,bottom-south),
                               (min(right,panel_x),south+.0005,top-south), p["surface"],"XZ",p["color"]))
        if left < foot_x and right > panel_x:
            parts.append(patch("Plinth top", (max(left,panel_x),bottom-plinth,plinth-.0005),
                               (min(right,foot_x),top-plinth,plinth),p["surface"],"XY",p["color"]))
        if right > foot_x:
            parts.append(dict(p,min=vec((max(left,foot_x),*low[1:]))))

    # The two folds are edge-on in the stock view. Carry the source column around
    # the east faces so the body remains attached in side and first-person views.
    for x, base, ceiling, label in [(panel_x,plinth,faces["east panel"][1][2],"East panel"),
                                    (foot_x,0.,plinth,"East foot")]:
        column = int((x+.5)*32)
        first, last = np.flatnonzero(source[:,column,3])[[0,-1]]
        u_low, u_high = (15-last)/32, (16-first)/32
        y_min = south if x == panel_x else u_low-ceiling
        y_max = u_high-base
        z_max = min(ceiling,u_high-y_min)
        width = int(np.ceil((y_max-y_min)*128))
        height = int(np.ceil((z_max-base)*128))
        row, col = np.mgrid[:height,:width]
        y = y_max - (col+.5)*(y_max-y_min)/width
        z = z_max - (row+.5)*(z_max-base)/height
        source_row = np.floor(16-(y+z)*32).astype(int)
        valid = (source_row>=0) & (source_row<32)
        if x == foot_x:
            # Stop where each original relief strip meets this side.
            for p in model["parts"]:
                low, high = vector(p["min"]), vector(p["max"])
                if not low[0] <= x < high[0]:
                    continue
                crown = p["surfaceAxis"] == "XY"
                lo = low[1] + (high[2] if crown else low[2])
                hi = (high[1] if crown else low[1]) + high[2]
                below = (z < high[2]) if crown else (y > low[1])
                valid &= ~((y+z>=lo) & (y+z<=hi) & below)
        skin = np.zeros((height,width,4),dtype=np.uint8)
        skin[valid] = source[source_row[valid],column]
        parts.append(patch(label,(x,y_min,base),(x+.0005,y_max,z_max),surface(skin),"YZ","#FFFFFF"))
    result = deepcopy(model)
    result.update(id=model["id"]+"MetalWallFoot",sourcePrototypes=[],parts=parts)
    result["spriteStates"][model["referenceState"]]["frames"][0]["parts"] = deepcopy(parts)
    return result


def supported_hatchet(wrapped):
    """Seat the LV624 hatchet between its grip and the wrapped parasite's cutting-edge contact."""
    template = next(m for m in yaml.safe_load((bm.WORLD_SOURCE/"garrison_loose_tools.yml").read_bytes())
                    if m["id"]=="CMU3DLooseHatchet")
    folder = bm.resource_file(template["referenceRsi"])
    meta = json.loads((folder/"meta.json").read_bytes())
    source = np.asarray(Image.open(folder/"icon.png").convert("RGBA"))
    # The grip touches the floor at the south edge of column 25. The cutting
    # edge touches the wrapped remains on the panel at the north edge of column 6.
    grip_x, edge_x = (25-15.5)/32, (6-15.5)/32
    grip_bottom = (15 - np.flatnonzero(source[:,25,3])[-1])/32
    edge_top = (16 - np.flatnonzero(source[:,6,3])[0])/32
    panel_y = min(vector(p["min"])[1] for p in wrapped["parts"] if p["label"]=="South panel")
    grip_depth = -grip_bottom/2
    edge_depth = edge_top/2 - panel_y - .127454
    slope = (edge_depth-grip_depth)/(edge_x-grip_x)
    solids = [(p["label"], vector(p["min"]),vector(p["max"])) for p in template["parts"] if " solid " in p["label"]]
    parts = []
    for row,column in zip(*np.nonzero(source[:,:,3])):
        x, up = (column-15.5)/32, (15.5-row)/32
        layers = [(label.split(" solid ")[0],hi[2]-lo[2]) for label,lo,hi in solids
                  if lo[0]<=x<hi[0] and lo[1]<=up<hi[1]]
        label, thickness = max(layers,key=lambda layer:layer[1])
        # Adjacent colored columns share a face along the slope, including
        # the thin cutting edge. Thickness is measured along the viewing ray.
        thickness = max(thickness,abs(slope)*math.sqrt(2)/32+.001)
        # In this pose the source vertical runs equally north and up. The
        # third box axis follows the viewing ray, preserving each texel outline.
        z = up/2 + grip_depth + slope*(x-grip_x) + thickness/(2*math.sqrt(2))
        center = np.array([x,up-z,z])
        half = np.array([1/(32*math.sqrt(2)),1/32,thickness])/2
        parts.append(dict(label=label,min=vec(center-half),max=vec(center+half),yaw=90,pitch=45,
                          color="#"+source[row,column,:3].tobytes().hex().upper()))
    model = dict(type="cmu3DModel",id="CMU3DPlanetHatchetOnRemains",label="Hatchet resting on parasite remains",
                 status="draft",sourcePrototypes=[],referencePrototype=template["referencePrototype"],
                 referenceRsi=template["referenceRsi"],referenceState="icon",sourceDirections=1,
                 sourceSpriteOffset="0,0",sourceSpriteRotates=True,useEntityRotation=True,placement="surface",
                 parts=parts,spriteStates={"icon":dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
    return model,source,f"{template['referenceRsi']} ({meta['license']})\n{meta['copyright']}\n"


def main(check):
    occupied = set()
    for path in bm.SOURCE.rglob("*.yml"):
        if path in (MODELS,ART):
            continue
        data = path.read_bytes()
        occupied.update(map(int,re.findall(rb"(?m)^  atlasIndex: (\d+)",data)))
        for proto in SOURCES:
            assert not re.search(rb"(?m)^  sourcePrototypes:(?:\r?\n  - [^\r\n]+)*?\r?\n  - "+
                                 proto.encode()+rb"\r?$",data),(path,proto)
    art, skins, models, originals, licenses = [],{},[],{},[]
    def surface(strip):
        data = bm.surfaces.png_bytes(Image.fromarray(strip))
        if data not in skins:
            slot = 36300+len(art)
            assert slot<=36863 and slot not in occupied
            uid = f"CMU3DPlanetGroundRemainsSurface{slot}"
            file = TEXTURES/(uid+".png")
            emit(file,data,check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            skins[data] = uid
        return skins[data]
    for proto,(rsi,state) in SOURCES.items():
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/"meta.json").read_bytes())
        assert dict(name=state) in meta["states"]
        src = np.asarray(Image.open(folder/(state+".png")).convert("RGBA"))
        assert src.shape==(32,32,4) and set(np.unique(src[:,:,3]))=={0,255}
        licenses.append(f"{rsi} ({meta['license']})\n{meta['copyright']}\n")
        parts = []
        for x in range(32):
            spans = np.flatnonzero(np.diff(np.r_[False,src[:,x,3]>0,False])).reshape(-1,2)
            for top,bottom in spans.tolist():
                h,label = relief(proto,x,top,bottom)
                seam = bottom-h
                z = h/32+.001
                front,back = (16-seam)/32-z,(16-top)/32-z
                left,right = (x-16)/32,(x-15)/32
                parts.append(patch(label+" crown",(left,front,z-.001),(right,back,z),
                                   surface(src[top:seam,x:x+1]),"XY","#FFFFFF"))
                if h:
                    parts.append(patch(label+" face",(left,front,0),(right,back,z-.001),
                                       surface(src[seam:bottom,x:x+1]),"XZ","#FFFFFF"))
        assert len(parts)<=128
        model = dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label=proto,status="draft",
                     sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,referenceState=state,
                     sourceDirections=1,sourceSpriteOffset="0,0",sourceSpriteRotates=True,useEntityRotation=True,placement="surface",
                     parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
        models.append(model)
        originals[model["id"]] = src.reshape(-1,4)
        if proto == "Ash":
            platform = next(m for m in yaml.safe_load((bm.WORLD_SOURCE/"colony_architecture_platforms.yml").read_bytes())
                            if m["id"] == "CMU3DColonyPlatformRMCPlatformHybrisaStone")
            cap, = [part for part in platform["parts"] if part.get("surfaceAxis") == "XY"]
            low, high = vector(cap["min"]), vector(cap["max"])
            perched = deepcopy(model)
            perched.update(id=model["id"]+"WestStoneLip", sourcePrototypes=[])
            moved = 0
            for part in perched["parts"]:
                a, b = vector(part["min"]), vector(part["max"])
                # The west-facing cap turns its local Y interval onto world X.
                if not low[1] <= (a[0]+b[0])/2 <= high[1]:
                    continue
                assert part["label"] == "Loose ash crown"
                lift = high[2]+.0005
                # Rise and retreat equally to retain the entire source texel.
                # The grain's center must still rest inside the cap.
                assert -high[0] <= (a[1]+b[1])/2-lift <= -low[0]
                part["min"] = vec((a[0],a[1]-lift,a[2]+lift))
                part["max"] = vec((b[0],b[1]-lift,b[2]+lift))
                moved += 1
            assert moved == 1
            perched["spriteStates"][state]["frames"][0]["parts"] = deepcopy(perched["parts"])
            models.append(perched)
            originals[perched["id"]] = originals[model["id"]]
        if proto == "RMCParasiteProp":
            wrapped = metal_wall_pose(model,src,surface)
            models.append(wrapped)
            originals[wrapped["id"]] = originals[model["id"]]
            hatchet, source, attribution = supported_hatchet(wrapped)
            models.append(hatchet)
            originals[hatchet["id"]] = source.reshape(-1,4)
            licenses.append(attribution)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt","\n".join(licenses).encode(),check)
    y,x = np.mgrid[:32,:32]
    rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()-15.5)/32))
    with TemporaryDirectory() as work:
        original_source = bm.surfaces.SOURCE
        try:
            bm.surfaces.SOURCE = Path(work)
            shutil.copy(ART,work)
            bm.surfaces.load_surfaces.cache_clear()
            for model in bm.load_models(MODELS):
                file = GLB_STAGE/(model["id"]+".glb")
                emit(file,bm.glb_bytes(model),check)
                roots,trace = placed_meshes(file,standalone=True)
                h,color = trace(roots[None],rays,oblique=True,srgb_factors=True)
                src = originals[model["id"]]
                paint = src[:,3]>0
                assert np.array_equal(np.isfinite(h),paint) and np.array_equal(color[paint],src[paint]),model["id"]
        finally:
            bm.surfaces.SOURCE = original_source
            bm.surfaces.load_surfaces.cache_clear()
    print(len(models),"models;",len(art),"surfaces;",len(models)*1024,"matched source samples.")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
