"""Charon temple vessels and partially buried fragments in stock RSI direction order."""
import argparse
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, GLB_STAGE, emit, patch
from planet_placed_glb_check import placed_meshes

SOURCE = bm.WORLD_SOURCE / "planet_temple_vessels.yml"
ART = SOURCE.with_name("planet_temple_vessels_art.yml")
DIR = RESOURCES / "Textures/CMU14/ThreeD/PlanetTempleVessels"
RSI = "CMU14/Structures/CM13/black_goo_stuff.rsi"
SUBMERGED = "CMUCharonsCrucibleBlackgoocontainerSubmerged"
STATES = {1: ("CMUBlackgoocontainer",1), 2: ("CMUBlackgoocontainerBlackgoocontainer2",4),
          4: (SUBMERGED,8), 5: (SUBMERGED+"Blackgoocontainer5",4)}


def sections(image):
    """Merge vertical spans sharing the same silhouette, keeping holes between shards."""
    solid = image[:,:,3] == 255
    assert np.array_equal(solid,image[:,:,3]>0)
    active = {}
    for x,col in enumerate(np.vstack([solid.T,np.zeros((1,32),bool)])):
        spans = {tuple(r) for r in np.flatnonzero(np.diff(np.r_[False,col,False])).reshape(-1,2).tolist()}
        for (t,b),l in list(active.items()):
            if (t,b) not in spans:
                yield l,t,x,b
                del active[t,b]
        for run in sorted(spans):
            active.setdefault(run,x)


def frame(sheet,index):
    l,t = index % (sheet.width//32)*32,index // (sheet.width//32)*32
    return np.asarray(sheet.crop((l,t,l+32,t+32)))


def build(check):
    used = {int(n) for f in bm.WORLD_SOURCE.parent.rglob("*.yml") if f!=ART
            for n in re.findall(rb"(?m)^\s*atlasIndex:\s*(\d+)",f.read_bytes())}
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/"meta.json").read_bytes())
    assert {s["name"]:s.get("directions",1) for s in meta["states"]} == {
        "blackgoocontainer"+str(k):n for k,(_,n) in STATES.items()}
    known,art,models,expected = {},[],[],{}

    def register(crop):
        key = crop.shape,crop.tobytes()
        if key not in known:
            slot = 30632+len(art)
            assert slot < 31000 and slot not in used,slot
            uid = f"CMU3DPlanetTempleVesselFace{slot}"
            path = DIR/(uid+".png")
            emit(path,bm.surfaces.png_bytes(Image.fromarray(crop)),check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,
                            texture="/"+path.relative_to(RESOURCES).as_posix()))
            known[key] = uid
        return known[key]

    for k,(proto,count) in STATES.items():
        state = "blackgoocontainer"+str(k)
        sheet = Image.open(folder/(state+".png")).convert("RGBA")
        ids = [f"CMU3DPlanetTempleVessel{k}Pose{i}" for i in range(count)]
        for index,uid in enumerate(ids):
            image = frame(sheet,index)
            parts = []
            for n,(l,t,r,b) in enumerate(sections(image)):
                # The original projection advances north and up by the same scale.
                # Fold the upper band over the crown, keeping buried vessels low.
                # Nested open rims sit proud of the closed body. The sloping
                # buried crown tapers to ground where the broken tip disappears.
                left,right = (l-16)/32,(r-16)/32
                if (k,index) == (2,0):
                    # The open vessel flares over a narrower foot. Keep the
                    # rear rim inside the footprint of the lower bands so the
                    # carved wall does not push it over the next vessel.
                    cap = min(6,(b-t)//2)
                    rise = b-t-cap
                    north = -12/32
                    south = north-cap/32
                    lip = (16-b)/32-south
                    z = lip+rise/32
                    if b>=29 and lip>0:
                        parts.append(patch(f"Foot {n}",(left,(16-b)/32,0),(right,north,lip),
                                           register(image[b-1:b,l:r]),"XZ","#FFFFFF"))
                else:
                    ratio = {1:.5,2:.65,4:.26,5:.1}[k]
                    if (k,index) == (4,1):
                        ratio = .38
                    if (k,index) == (4,7) and l >= 22:
                        ratio = 0
                    rise = min(b-t-1,round((b-t)*ratio))
                    lip = { (4,1):.001, (4,7):.001 if l<13 else 0 }.get((k,index),0) if rise else 0
                    south = (16-b)/32-lip
                    north = (16-t-rise)/32 - lip - (0 if rise else .001)
                    z = max(rise/32+lip,.001)
                parts.append(patch(f"Crown {n}",(left,south+.001 if rise else south,lip if (k,index)==(2,0) else 0),
                                   (right,north,z),register(image[t:b-rise,l:r]),"XY","#FFFFFF"))
                if rise:
                    parts.append(patch(f"Fluting {n}",(left,south,lip),(right,south+.001,z),
                                       register(image[b-rise:b,l:r]),"XZ","#FFFFFF"))
            model = dict(type="cmu3DModel",id=uid,label=f"Temple vessel {k} pose {index}",status="draft",
                         sourcePrototypes=[] if index else [proto],referencePrototype=proto,referenceRsi=RSI,
                         referenceState=state,sourcePinnedFacing=True,sourceDirections=count,referenceDirection=index,parts=parts)
            if count>1:
                model["directionalModels"] = ids
            if k == 2:
                # A saved open vessel shares its grid cell with the carved wall.
                # Clear its actual foot, preserving the saved pivot and other sites.
                model["backWallMountTargets"] = ["CMUWallEngineerRuinsCarved"]
            models.append(model)
            expected[uid] = image.reshape(-1,4)
    emit(SOURCE,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(DIR/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    y,x = np.mgrid[:32,:32]
    xy = np.column_stack(((x.ravel()-15.57)/32,(y.ravel()-15.39)/32))
    for model in bm.load_models(SOURCE):
        uid = model["id"]
        path = GLB_STAGE/(uid+".glb")
        emit(path,bm.glb_bytes(model),check)
        roots,trace = placed_meshes(path,standalone=True)
        depth,c = trace(roots[None],xy,oblique=True)
        ref = expected[uid]
        hit = np.isfinite(depth)
        assert np.array_equal(hit,ref[:,3]>0) and np.array_equal(c[hit],ref[hit]),uid
    print(len(models),len(art),sum(len(m["parts"]) for m in models))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
