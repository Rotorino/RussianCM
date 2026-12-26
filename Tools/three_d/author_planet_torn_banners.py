"""Charon temple banners and their carved support. Both remain removable entities."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, GLB_STAGE, emit, patch, vec
from author_planet_landing_signs import rectangles, fit_mount
from planet_placed_glb_check import placed_meshes

MODELS = bm.WORLD_SOURCE / "planet_torn_banners.yml"
ART = MODELS.with_name("planet_torn_banners_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetTornBanners"
BASE = "CMU14/Structures/CharonsCrucible/"
BANNER = "CMUCharonsCrucibleSignFlagSimpleAncientTorn"
PILLAR = "CMUCharonsCruciblePropEngineerRuinsPillarsTall"
SPECS = [(BANNER+"1","small_ruinbanner_1"),(BANNER+"Desat","old_ruinbanner_0"),
         (BANNER+"Desat1","old_ruinbanner_1"),(BANNER+"Desat2","old_ruinbanner_2"),
         (PILLAR,"pillar_tall")]


def backing(image,base,stone):
    # The oblique source view projects each row of return depth one pixel
    # higher. Leave every opening in the stone and every torn thread clear.
    solid = image[:,:,3]>0
    if stone:
        sections = [("Capital",15,32,10),("Shaft",32,80,5),("Plinth",80,96,1)]
    else:
        sections = [("Crossbar",0,5,2),("Folded cloth",5,base,1)]
    for label,top,end,depth in sections:
        mask = solid.copy()
        for n in range(1,depth+1):
            mask[n:] &= solid[:-n]
        mask[:max(depth,top)] = False
        mask[end:] = False
        for l,t,r,b in rectangles(mask):
            rgb = image[t:b,l:r,:3].reshape(-1,3)
            color = bytes(rgb[np.argmin(rgb.astype(int).sum(axis=1))]).hex().upper()
            yield dict(label=label,min=vec(((l-16)/32,.001,(base-b)/32)),
                       max=vec(((r-16)/32,depth/32,(base-t)/32)),color="#"+color)


def build(check):
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f!=ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    models,art,credits,refs = [],[],{},{}
    for slot,(proto,state) in enumerate(SPECS,30870):
        assert slot not in used,slot
        stone = proto==PILLAR
        rsi = BASE+("engineerpillar.rsi" if stone else "ruined_banner.rsi")
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/"meta.json").read_bytes())
        assert {"name":state} in meta["states"]
        credits[rsi] = f"{rsi} ({meta['license']})\n{meta['copyright']}\n"
        im = Image.open(folder/(state+".png")).convert("RGBA")
        img = np.asarray(im)
        assert im.size==(32,96 if stone else 48) and set(np.unique(img[:,:,3]))=={0,255}
        l,t,r,b = im.getbbox()
        surface = f"CMU3DPlanetTempleFabricOrStone{slot}"
        path = DIR/(surface+".png")
        emit(path,bm.surfaces.png_bytes(im.crop((l,t,r,b))),check)
        art.append(dict(type="cmu3DSurface",id=surface,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
        parts = list(backing(img,b,stone))
        parts.append(patch("Carving" if stone else "Drape",((l-16)/32,0,0),
                           ((r-16)/32,.001,(b-t)/32),surface,"XZ","#FFFFFF"))
        if state=="small_ruinbanner_1":
            # Two diagonal stays clear the stone lip and the vessel in front.
            fit_mount(parts,np.pad(img,((0,0),(16,16),(0,0))),b,(17,((-6.5,8),(4.5,8))))
        if state=="old_ruinbanner_0":
            # Behind the stone but above a closed vessel, including after
            # the pillar breaks. The foot follows the last intact thread.
            fit_mount(parts,np.pad(img,((0,0),(16,16),(0,0))),b,
                      (17,((-1.5,7.5),)),support_z=7/32)
            parts.append(dict(label="Stay",min=vec((-1.75/32,0,0)),
                              max=vec((-1.25/32,.5/32,7/32)),color=parts[1]["color"]))
        uid = "CMU3DPlanetTemple"+"".join(s.title() for s in state.split("_"))
        offset = 1 if stone else .25
        models.append(dict(type="cmu3DModel",id=uid,label=state.replace("_"," "),status="draft",
                           sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,referenceState=state,
                           sourceDirections=1,sourcePinnedFacing=True,groundOffset=vec((0,offset+(im.height/2-b)/32)),
                           parts=parts))
        refs[uid] = img,b
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(DIR/"LICENSE.txt","\n".join(credits.values()).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        uid = model["id"]
        path = GLB_STAGE/(uid+".glb")
        emit(path,bm.glb_bytes(model),check)
        img,base = refs[uid]
        y,x = np.indices(img.shape[:2])
        rays = np.column_stack(((x.ravel()-15.5)/32,(y.ravel()+.5-base)/32))
        roots,trace = placed_meshes(path,standalone=True)
        depth,c = trace(roots[None],rays,oblique=True)
        hit = np.isfinite(depth)
        rgba = img.reshape(-1,4)
        assert np.array_equal(hit,rgba[:,3]>0) and np.array_equal(c[hit],rgba[hit]),uid
        print(uid,len(model["parts"]),int(hit.sum()))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
