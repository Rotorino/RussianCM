"""Model the mapped landing signs with their original faces, frames and mounting posts."""
import argparse
from copy import deepcopy
import json
import math
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, GLB_STAGE, emit, patch, vec
from planet_placed_glb_check import placed_meshes


MODELS = bm.WORLD_SOURCE / "planet_landing_signs.yml"
ART = MODELS.with_name("planet_landing_signs_art.yml")
TEXTURES = RESOURCES / "Textures/CMU14/ThreeD/PlanetLandingSigns"
RSI = "_RMC14/Structures/landing_signs.rsi"
# First and last rows of the sign casing. Above and below it the source
# shows lamps, bars, mounting legs or snow. The paired Trijent panels
# use the same mounting assembly.
CASINGS = {"banerjeesterminal_sign":(16,43), "banerjeeswelcome_sign":(7,34),
           "chances_claim":(25,48), "dam_sign":(13,50), "dam_sign_2":(13,50),
           "fort_biceps":(30,52), "hybrisamedical_sign":(19,48), "hybrisamining_sign":(12,48),
           "hybrisa_sign":(12,48), "ice_sign":(18,49), "laz_sign":(16,49), "laz_sign_fixed":(16,49),
           "nereidcargo_sign":(10,53), "nereidspaceport_sign":(16,47), "new_varadero":(30,52),
           "red_sign":(18,48), "sorokyne":(18,49), "sorokyne_1":(20,49)}


def rectangles(mask):
    """Merge matching painted row spans vertically, retaining slots between posts."""
    active = {}
    for y,row in enumerate(np.vstack((mask,np.zeros((1,mask.shape[1]),bool)))):
        edges = np.flatnonzero(np.diff(np.r_[False,row,False])).reshape(-1,2)
        runs = {tuple(pair) for pair in edges.tolist()}
        for (l,r),top in list(active.items()):
            if (l,r) not in runs:
                yield l,top,r,y
                del active[l,r]
        for pair in sorted(runs):
            active.setdefault(pair,y)


def body(pixels, state, baseline):
    top,bottom = CASINGS[state]
    opaque = pixels[:,:,3]==255
    parts = []
    for name,t,b,depth in (("Upper fittings",0,top,2),("Sign casing",top,bottom,4),
                           ("Mounting frame",bottom,64,3)):
        # A solid return extends north: its upper surface projects into pixels
        # above its front. Keep the entire return inside the opaque original.
        mask = opaque.copy()
        for shift in range(1,depth+1):
            mask[shift:] &= opaque[:-shift]
        mask[:max(t,depth)] = False
        mask[b:] = False
        for l,y,r,end in rectangles(mask):
            sample = pixels[y:end,l:r,:3].reshape(-1,3)
            shade = sample[np.argmin(sample.astype(int).sum(axis=1))]
            # The feet share a narrow gap between the Hybrisa handrail and
            # the hull. Keep the upper frame deep and taper only its bottom.
            reach = .5 if state=="hybrisa_sign" and end>baseline-2 else depth
            parts.append(dict(label=name,min=vec(((l-32)/32,.001,(baseline-end)/32)),
                              max=vec(((r-32)/32,reach/32,(baseline-y)/32)),
                              color="#"+bytes(shade).hex().upper()))
    return parts


# Distances in source pixels. Each rear stay meets a painted part of the frame.
# The shoe and its attachment share a source-view ray. This allows a casing
# to stand clear of adjacent mapped furniture without moving its printed face
# in the stock projection or changing the saved pivot.
MOUNTS = {
    "nereidcargo_sign": (12, ((-14,1),(4,1),(14,1))),
    "nereidspaceport_sign": (22, ((-11,29.25),(-.5,31.25),(15,31.25))),
    "hybrisamining_sign": (26, ((-17,.75),(-.5,9.75),(11,29.25))),
    "hybrisamedical_sign": (13, ((-17,1),(-4.5,10),(5.5,14))),
    "hybrisa_sign": (34.375, ((-16,7.5),(-4.5,10),(18,7.5))),
}


def fit_mount(parts, pixels, baseline, mount, support_z=0, shoe="Ground shoe"):
    rise_pixels, anchors = mount
    rise = rise_pixels/32
    for part in parts:
        for key in ("min","max"):
            x,y,z = map(float,part[key].split(","))
            part[key] = vec((x,y-rise,z+rise))
    stays = []
    for px,py in anchors:
        x,height = px/32,py/32
        thickness = 1/64
        half_end = thickness/(2*math.sqrt(2))
        z0,z1 = support_z+half_end,height+rise-.001-half_end
        cz = (z0+z1)/2
        cy = height-cz
        half_length = (z1-z0)/math.sqrt(2)
        texel = pixels[math.floor(baseline-py),math.floor(32+px)]
        assert texel[3]==255
        color = "#"+bytes(texel[:3]).hex().upper()
        stays.append(dict(label="Rear foot brace",color=color,yaw=-90,pitch=45,
                          min=vec((x-half_length,cy-1/32,cz-thickness/2)),
                          max=vec((x+half_length,cy+1/32,cz+thickness/2))))
        shoe_y = height-support_z
        stays.append(dict(label=shoe,color=color,
                          min=vec((x-1/32,shoe_y-1/64,support_z)),max=vec((x+1/32,shoe_y+1/64,support_z+1/64))))
    parts[:0] = stays


def main(check):
    index = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    mapped = [p for p in index["prototypes"] if (p.get("sprite") or {}).get("sprite")==RSI and p["instanceCount"]]
    rsi = bm.resource_file(RSI)
    meta = json.loads((rsi/"meta.json").read_bytes())
    states = {s["name"]:s for s in meta["states"]}
    occupied = {int(n) for f in bm.WORLD_SOURCE.glob("*.yml") if f!=ART
                for n in re.findall(rb"(?m)^  atlasIndex: (\d+)",f.read_bytes())}
    art, models, expected = [],[],{}
    # Keep the original sequence of atlas slots. Two repeated animation
    # frames share the earlier identical artwork, leaving room for Banerjee.
    canal = {"banerjeesterminal_sign":36008, "banerjeeswelcome_sign":36009}
    # Both Trijent signs have identical translucent details. Share the first.
    aliases = {36008:36006, 36009:36007, 36024:36022}
    encoded = {}
    next_slot = 36000
    for p in sorted(mapped,key=lambda p:(p["sprite"]["state"] in canal, p["id"])):
        proto,sprite = p["id"],p["sprite"]
        state = sprite["state"]
        assert states[state].get("directions",1)==1 and not sprite.get("noRot") and not sprite.get("offset")
        delays, = states[state].get("delays",[[1.]])
        sheet = Image.open(rsi/(state+".png")).convert("RGBA")
        columns = sheet.width//64
        frames = []
        for i in range(len(delays)):
            x,y = (i%columns)*64,(i//columns)*64
            frames.append(np.array(sheet.crop((x,y,x+64,y+64))))
        baseline = max(int(np.where(frame[:,:,3])[0].max())+1 for frame in frames)
        poses = []
        for pixels in frames:
            parts = body(pixels,state,baseline)
            for name,mask in (("Printed sign and frame",pixels[:,:,3]==255),
                              ("Translucent source details",(pixels[:,:,3]>0)&(pixels[:,:,3]<255))):
                ys,xs = np.where(mask)
                if not len(xs):
                    continue
                l,r,t,b = int(xs.min()),int(xs.max()+1),int(ys.min()),int(ys.max()+1)
                img = Image.fromarray(np.where(mask[:,:,None],pixels,0)[t:b,l:r])
                data = bm.surfaces.png_bytes(img)
                if state in canal:
                    slot = canal[state]
                else:
                    slot = next_slot
                    next_slot += 1
                    if slot in aliases:
                        slot = aliases[slot]
                        assert data == encoded[slot], (state, slot)
                assert slot not in occupied and slot<=36863
                uid = f"CMU3DPlanetLandingSignSurface{slot}"
                if slot in encoded:
                    assert data == encoded[slot]
                else:
                    encoded[slot] = data
                    path = TEXTURES/(uid+".png")
                    emit(path,data,check)
                    art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
                parts.append(patch(name,((l-32)/32,0,(baseline-b)/32),((r-32)/32,.001,(baseline-t)/32),uid,"XZ","#FFFFFF"))
            if state in MOUNTS:
                fit_mount(parts,pixels,baseline,MOUNTS[state])
            assert len(parts)<=128,(proto,len(parts))
            poses.append(dict(parts=parts))
        model = dict(type="cmu3DModel",id="CMU3DPlanet"+proto,label=proto,status="draft",sourcePrototypes=[proto],
                     referencePrototype=proto,referenceRsi=RSI,referenceState=state,sourceDirections=1,
                     sourceSpriteOffset="0,0",sourceSpriteRotates=True,useEntityRotation=True,
                     rotateGroundOffset=True,groundOffset=vec((0,(32-baseline)/32)),parts=deepcopy(poses[0]["parts"]),
                     spriteStates={state:dict(frames=poses,delays=delays)})
        models.append(model)
        expected[model["id"]] = frames,baseline,delays
        if state=="laz_sign_fixed":
            for host,support,mount in (("Counter",.86,(24,((-12,18),(12,18)))),
                                       ("Platform",.39,(13,((-15.5,8),(15,8))))):
                mounted = deepcopy(model)
                mounted.update(id=model["id"]+host,sourcePrototypes=[])
                for frame,pixels in zip(mounted["spriteStates"][state]["frames"],frames):
                    fit_mount(frame["parts"],pixels,baseline,mount,support_z=support,shoe=host+" shoe")
                mounted["parts"] = deepcopy(mounted["spriteStates"][state]["frames"][0]["parts"])
                models.append(mounted)
                expected[mounted["id"]] = frames,baseline,delays
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    art.sort(key=lambda entry:entry["atlasIndex"])
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    for model in bm.load_models(MODELS):
        file = GLB_STAGE/(model["id"]+".glb")
        emit(file,bm.glb_bytes(model),check)
        frames,baseline,delays = expected[model["id"]]
        y,x = np.mgrid[:64,:64]
        rays = np.column_stack(((x.ravel()-31.5)/32,(y.ravel()+.5-baseline)/32))
        for i,pixels in enumerate(frames):
            roots,trace = placed_meshes(file,standalone=True,
                                          animation=model["referenceState"] if len(frames)>1 else None,
                                          seconds=sum(delays[:i])+.001)
            depth,rgba = trace(roots[None],rays,oblique=True)
            frame = pixels.reshape(-1,4)
            ink = frame[:,3]>0
            assert np.array_equal(np.isfinite(depth),ink) and np.array_equal(rgba[ink],frame[ink]),model["id"]
    print(f"{len(models)} landing signs, {len(art)} atlas surfaces, {sum(len(v[0]) for v in expected.values())*4096} matching silhouette and RGBA samples.")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
