"""Carve the two fixed colossal warriors and separate the painted shadow from the stone."""
import argparse
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
from PIL import ImageColor
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch, vec
import inventory

MODELS = bm.WORLD_SOURCE / "planet_colossal_warriors.yml"
ART = MODELS.with_name("planet_colossal_warriors_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetColossalWarriors"
PREFIX = "CMUHunterShipPlacedObjStructurePropHunterAncientTempleGiantStatueAncientStatue"
RSI = "CMU14/HunterShip/obj/structures/props/hunter/ancientstatue.rsi"


def carving(frame, east, skin):
    # Work in south-frame coordinates. The east drawing mirrors every texel.
    drawing = frame[:, ::-1] if east else frame
    rows, cols = np.indices(drawing.shape[:2])
    staff = cols < np.interp(rows, [0,23,37,49,56,93,112], [41,38,33,31,26,20,21])
    parts = []

    def stone_patch(label, rect, lower, upper, axis, pixels):
        l,t,r,b = rect
        image = pixels[t:b,l:r]
        if not image[:,:,3].any():
            return
        if east:
            lower,upper = (-upper[0],*lower[1:]),(-lower[0],*upper[1:])
            image = image[:,::-1]
        parts.append(patch(label, lower, upper, skin(image), axis, "#FFFFFF"))

    for shaft in (True, False):
        mask = (drawing[:,:,3] == 255) & (staff if shaft else ~staff)
        pixels = np.where(mask[:,:,None],drawing,0)
        for left in range(0,80,4):
            occupied = np.where(mask[:,left:left+4].any(axis=1))[0]
            for group in np.split(occupied, np.where(np.diff(occupied) != 1)[0]+1):
                if not group.size:
                    continue
                t,b = group[0].item(),group[-1].item()+1
                xs = np.where(mask[t:b,left:left+4].any(axis=0))[0]
                l,r = left+xs[0].item(),left+xs[-1].item()+1
                # The narrow staff projects in front of the figure. The feet
                # terminate six source rows above its tip on the same cap.
                front = 0 if shaft else min(112-b,6+int(abs((l+r)/2-52)/4))
                depth = min(3 if shaft else 15, (b-t)//2)
                seam = t+depth
                x0,x1 = (l-40)/32,(r-40)/32
                y0,y1 = front/32,(front+depth)/32
                z0,z1 = (112-b-front)/32,(112-seam-front)/32
                stone_patch("Carved face",(l,seam,r,b),(x0,y0,z0),(x1,y0+.001,z1),"XZ",pixels)
                if depth:
                    stone_patch("Carved upper edge",(l,t,r,seam),(x0,y0,z1-.001),(x1,y1,z1),"XY",pixels)
                # Place a solid core behind each cut surface. Its complete
                # projection, including the upper edge, must stay inside ink.
                best = None
                for start in range(l,r):
                    for end in range(start+1,r+1):
                        filled = np.flatnonzero(mask[t:b,start:end].all(axis=1))+t
                        for span in np.split(filled,np.where(np.diff(filled)!=1)[0]+1):
                            if len(span)<2:
                                continue
                            top,base = span[0].item(),span[-1].item()+1
                            thick = min(depth, (base-top)//2)
                            if not thick:
                                continue
                            top = max(seam,top+thick)
                            score = (base-top)*(end-start)*thick
                            if score>0 and (best is None or score>best[0]):
                                best = (score,start,end,top,base,thick)
                if best:
                    _,start,end,top,base,thick = best
                    a,c = (start-40)/32,(end-40)/32
                    if east:
                        a,c = -c,-a
                    z = (112-base-front)/32
                    parts.append(dict(label="Carved stone" if z==0 and not shaft else "Stone core",
                                      min=vec((a,y0+.001,z)),max=vec((c,(front+thick)/32,(112-top-front)/32-.001)),
                                      color="#"+bytes(drawing[base-1,start,:3]).hex().upper()))
    shade = np.where(((drawing[:,:,3]>0)&(drawing[:,:,3]<255))[:,:,None],drawing,0)
    ys,xs = np.where(shade[:,:,3])
    l,t,r,b = int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)
    stone_patch("Original cast shadow",(l,t,r,b),((l-40)/32,(112-b)/32,0),
                ((r-40)/32,(112-t)/32,.001),"XY",shade)
    assert len(parts)<=128 and any(p["label"]=="Carved stone" for p in parts)
    return parts


def main(check):
    sources = [p.read_bytes() for p in bm.WORLD_SOURCE.glob("*.yml") if p not in (ART,MODELS)]
    occupied = {int(v) for s in sources for v in re.findall(rb"(?m)^  atlasIndex: (\d+)",s)}
    assert not any(re.search(rb"(?m)^  - "+PREFIX.encode(),s) for s in sources)
    defs = RESOURCES/"Prototypes/CMU14/Maps/Ships/HunterShip/huntership_visuals.yml"
    definitions = {d["id"]:d for d in inventory.load_yaml(defs.read_bytes())}
    art,models,skins = [],[],{}

    def skin(pixels):
        key = pixels.shape,pixels.tobytes()
        if key not in skins:
            slot = 35300+len(skins)
            assert slot not in occupied and slot<=36863
            uid = f"CMU3DPlanetColossalWarriorSurface{slot}"
            file = TEXTURES/(uid+".png")
            emit(file,bm.surfaces.png_bytes(Image.fromarray(pixels)),check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            skins[key] = uid
        return skins[key]

    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    for facing,suffix,d in (("South","Offset8x59",0),("East","Offset24x59",2)):
        proto = PREFIX+facing+suffix
        definition = definitions[proto]
        sprite = inventory.component_map(definitions[definition["parent"]])["Sprite"] | inventory.component_map(definition)["Sprite"]
        state = sprite["layers"][0]["state"]
        assert sprite["overrideDir"]==facing and sprite["noRot"] and sprite["enableOverrideDir"] and sprite["sprite"]==RSI
        assert {"name":state,"directions":4} in meta["states"]
        sheet = np.asarray(Image.open(folder/(state+".png")).convert("RGBA"))
        frame = sheet[d//2*112:(d//2+1)*112,:80]
        assert np.array_equal(frame[:,::-1] if d==2 else frame,sheet[:112,:80])
        parts = carving(frame,d==2,skin)
        # The native solid pass alpha-tests surfaces. For the six seated poses
        # composite only the shadow texels over the actual source cap color.
        from author_planet_statue_pedestal import GIANT_PROTO
        cap_sprite = inventory.component_map(definitions[GIANT_PROTO])["Sprite"]
        cap_layer, = cap_sprite["layers"]
        cap = np.asarray(Image.open(bm.resource_file(cap_sprite["sprite"])/(cap_layer["state"]+".png")).convert("RGBA"),dtype=np.uint32)
        cap = Image.fromarray(((cap*ImageColor.getcolor(cap_layer["color"],"RGBA")+127)//255).astype(np.uint8))
        shadow = parts[-1]
        assert shadow["label"]=="Original cast shadow"
        shade = np.where(((frame[:,:,3]>0)&(frame[:,:,3]<255))[:,:,None],frame,0)
        ys,xs = np.where(shade[:,:,3])
        l,t,r,b = int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)
        dx = round(32*(float(sprite["offset"].split(",")[0])-.5)) - 8
        dy = -round(32*(float(sprite["offset"].split(",")[1])-.5)) - 24
        assert 1<=l+dx<r+dx<=63 and 0<=t+dy<b+dy<=50
        patch_img = Image.fromarray(shade[t:b,l:r])
        backing = cap.crop((l+dx,t+dy,r+dx,b+dy))
        backing.alpha_composite(patch_img)
        backing.putalpha(patch_img.getchannel("A").point(lambda a: 255 if a else 0))
        slot = 35500+d
        assert slot not in occupied
        uid = "CMU3DPlanetColossalWarrior"+facing+"SeatedShadow"
        file = TEXTURES/(uid+".png")
        emit(file,bm.surfaces.png_bytes(backing),check)
        art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
        model = dict(type="cmu3DModel",id="CMU3DPlanetColossalWarrior"+facing,label="Colossal warrior facing "+facing.lower(),
                     status="draft",sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,referenceState=state,
                     sourceDirections=4,referenceDirection=d,sourcePinnedFacing=True,referenceTint="#FFFFFF",
                     sourceSpriteOffset=sprite["offset"],groundOffset=vec((float(sprite["offset"].split(",")[0]),.0938)),
                     parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1.])})
        models.append(model)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print([len(m["parts"]) for m in models],"parts;",len(art),"surfaces")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
