"""Build the mapped Bobda posts, tie cords and pennants from their original RSI directions."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
import inventory
from author_planet_terrain_flora import RESOURCES, emit, patch, vec
from map_fixture_batch import RSI_YAW_OFFSET

MODELS = bm.WORLD_SOURCE/"planet_streamers.yml"
ART = MODELS.with_name("planet_streamers_art.yml")
TEXTURES = RESOURCES/"Textures/CMU14/ThreeD/PlanetStreamers"
RSI = "_RMC14/Structures/Furniture/bobda_streamers.rsi"
DIRECTIONS = ("South","North","East","West")


def shape(image,state,d,side,skin):
    pixels = np.asarray(image)
    parts = []
    pole = state.startswith("post")
    if pole:
        cols = np.flatnonzero(pixels[31,:,3])
        l,r = int(cols[0]),int(cols[-1])+1
        x0,x1 = (l-16)/32,(r-16)/32
        # The three metal columns describe a round post with a highlighted face.
        # Carry its cap and reverse into depth within the three-pixel silhouette.
        parts.append(patch("Post cap",(x0,-.5,31/32-.001),(x1,-.5+1/32,31/32),skin(image.crop((l,0,r,1))),"XY","#FFFFFF"))
        parts.append(patch("Metal post",(x0,-.5,0),(x1,-.499,31/32),skin(image.crop((l,1,r,32))),"XZ","#FFFFFF"))
        parts.append(dict(label="Post return",min=vec((x0,-.499,0)),max=vec((x1,-.5+1/32,31/32-.001)),color="#55585A"))
        # Some post states already include the span running out of their clamp.
        pixels = pixels.copy()
        pixels[:,l:r] = 0
    rows,cols = np.where(pixels[:,:,3]!=0)
    if not len(cols):
        return parts
    l,r,t,b = int(cols.min()),int(cols.max())+1,int(rows.min()),int(rows.max())+1
    x0,x1 = (l-16)/32,(r-16)/32
    if r-l==1:
        # The side-on RSI is a single column looking along the flags' faces.
        # Lay this exact column along the taut line. Reuse the broadside art
        # on the vertical faces that become visible when the camera turns.
        z = 1.
        y0,y1 = -.5-z,.5-z
        parts.append(patch("Tie cord",(x0,y0,z-.001),(x1,y1,z),skin(image.crop((l,0,r,32))),"XY","#FFFFFF"))
        flag = side.crop((0,1,32,5))
        # The first three painted rows hang beneath the cord. Inset the end
        # knots so no flag projects past the end of the edge-on painting.
        parts.append(patch("Pennants along cord",(x0+.005,y0+3/32,z-3/32),(x0+.006,y1,z),
                           skin(flag.crop((0,1,29,4))),"YZ","#FFFFFF"))
    else:
        # Both the inlaid knots and the pennants hang off a narrow tie cord.
        seam = t+1
        parts.append(patch("Tie cord",(x0,-.5,(32-seam)/32-.001),(x1,-.5+1/32,(32-seam)/32),
                           skin(Image.fromarray(pixels[t:seam,l:r])),"XY","#FFFFFF"))
        parts.append(patch("Hanging pennants",(x0,-.5,(32-b)/32),(x1,-.499,(32-seam)/32),
                           skin(Image.fromarray(pixels[seam:b,l:r])),"XZ","#FFFFFF"))
    return parts


def main(check):
    source = bm.ROOT/"Resources/Prototypes/_RMC14/Entities/Structures/Furniture/bobda_streamers.yml"
    defs = {d["id"]:d for d in inventory.load_yaml(source.read_bytes())}
    resolver = inventory.Resolver(defs)
    counts = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())["maps"]
    mapped = sorted({p for m in counts for p in m["prototypeCounts"] if p in defs})
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    ndirs = {s["name"]:s.get("directions",1) for s in meta["states"]}
    art,skins,models = [],{},[]
    used = {int(slot) for p in bm.WORLD_SOURCE.glob("*.yml") if p!=ART
            for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",p.read_bytes())}

    def skin(image):
        data = bm.surfaces.png_bytes(image)
        if data not in skins:
            slot = 35900+len(art)
            assert slot not in used and slot<=36863
            uid = f"CMU3DPlanetStreamerSurface{slot}"
            file = TEXTURES/(uid+".png")
            emit(file,data,check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            skins[data] = uid
        return skins[data]

    side = Image.open(folder/"streamer.png").convert("RGBA").crop((0,0,32,32))
    for proto in mapped:
        resolved = resolver.resolve(proto)
        sprite = inventory.component_map(resolved)["Sprite"]
        state = sprite["state"]
        assert sprite["sprite"]==RSI and not sprite.get("noRot")
        sheet = Image.open(folder/(state+".png")).convert("RGBA")
        n = ndirs[state]
        ids = ["CMU3DPlanet"+proto+(DIRECTIONS[i] if n>1 else "") for i in range(n)]
        for d,uid in enumerate(ids):
            t,l = (d//2)*32,(d%2)*32
            frame = sheet.crop((l,t,l+32,t+32))
            parts = shape(frame,state,d,side,skin)
            if state=="post_off3":
                # The longitudinal tie terminates at this sleeve. Its front
                # lip covers the line end, one pixel above the lower mast.
                parts.append(patch("Cord clamp",(13/32,-17/32,17/32),(16/32,-.499,18/32),
                                   skin(frame.crop((29,15,32,16))),"XZ","#FFFFFF"))
            # In the Shiva assembly, the two offset sections share their lower
            # post's footprint. Their shafts lap side by side across one face.
            # Raise the attached span on the same projection line as the RSI.
            if d==0 and proto in ("RMCStreamerPoleOffset1","RMCStreamerPoleOffset3","RMCStreamerOrangeOffset"):
                for part in parts:
                    for corner in ("min","max"):
                        x,y,z = map(float,part[corner].split(","))
                        part[corner] = vec((x,y-15/32,z+15/32))
            offset = sprite.get("offset","0,0")
            model = dict(type="cmu3DModel",id=uid,label=resolved["name"],status="draft",
                         sourcePrototypes=[proto] if d==0 else [],referencePrototype=proto,referenceRsi=RSI,
                         referenceState=state,sourceDirections=n,sourceSpriteRotates=True,sourceSpriteOffset=offset,
                         groundOffset=offset,parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
            if n==4:
                model.update(referenceDirection=d,directionalModels=ids.copy(),yawOffset=RSI_YAW_OFFSET[d])
            else:
                model.update(useEntityRotation=True,rotateGroundOffset=True)
            models.append(model)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(f"{len(mapped)} mapped prototypes, {len(models)} direction models, {len(art)} source textures")


if __name__=="__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check",action="store_true")
    main(args.parse_args().check)
