"""Compare placed Hunter glow visibility and RGBA against the mapped RSI sprites on the same deck."""
import argparse
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
from PIL import Image

import build_models as bm
import inventory
from planet_placed_glb_check import placed_meshes


@lru_cache
def sprites():
    return inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"])


@lru_cache
def source(proto):
    sprite = inventory.component_map(sprites().resolve(proto))["Sprite"]
    folder = bm.resource_file(sprite["sprite"])
    meta = json.loads((folder/"meta.json").read_bytes())
    state = sprite["layers"][0]["state"]
    desc = next(s for s in meta["states"] if s["name"]==state)
    w,h = meta["size"]["x"],meta["size"]["y"]
    i = ["South","North","East","West"].index(sprite.get("overrideDir","South")) if desc.get("directions",1)==4 else 0
    with Image.open(folder/(state+".png")) as sheet:
        x,y = i%(sheet.width//w)*w,i//(sheet.width//w)*h
        pixels=np.array(sheet.crop((x,y,x+w,y+h)).convert("RGBA"))
    ox,oy = map(float,sprite.get("offset","0,0").split(","))
    return pixels,ox,oy,sprite.get("drawdepth","Objects")


def replay(scene_path, glb, viewer_cases=None):
    scene = json.loads(scene_path.read_bytes())
    roots,trace = placed_meshes(glb)
    entities = {e["id"]:e for e in scene["instances"] if e["id"] in roots}
    total=raised=occluded=fractional=0
    for uid,glow in entities.items():
        if glow.get("outdoorPresentation")!="unshaded Hunter glow":
            continue
        frame,ox,oy,_ = source(glow["prototype"])
        h,w=frame.shape[:2]
        y,x=np.where(frame[:,:,3]>0)
        gx,gy,_=glow["position"]
        wx,wy=gx+ox+(x+.5-w/2)/32,gy+oy+(h/2-y-.5)/32
        def sample(e):
            sx,_,neg_y=roots[e["id"]]["translation"]
            return trace(roots[e["id"]],np.stack((wx-sx,-wy-neg_y),axis=1))
        floor,rgba=sample(glow)
        assert np.array_equal(frame[y,x],rgba),(uid,(frame[y,x]!=rgba).any(axis=1).sum())
        behind = np.zeros(len(x),dtype=bool)
        translucent = np.zeros(len(x),dtype=bool)
        cover_rgba = np.zeros((len(x),4),dtype=np.uint8)
        nearby = []
        deck_height = np.full(len(x),-np.inf)
        for other,deck in entities.items():
            if not deck["modelId"].startswith("CMU3DHunterDeck"):
                continue
            cx,cy,_=deck["position"]
            if max(abs(cx-gx),abs(cy-gy))>5:
                continue
            nearby.append(deck)
            top,_ = sample(deck)
            deck_height=np.maximum(deck_height,top)
            tex,dx,dy,depth=source(deck["prototype"])
            th,tw=tex.shape[:2]
            if depth in ("FloorTiles","FloorObjects"):
                continue
            if depth=="HighFloorObjects" and (-(cy+dy-th/64),other) < (-(gy+oy-h/64),uid):
                continue
            col=np.floor(tw/2+(wx-cx-dx)*32).astype(int)
            row=np.floor(th/2+(cy+dy-wy)*32).astype(int)
            # Source fascia rows are vertical faces on the authored stair. From
            # overhead only its actual footprint can stand between glow and eye.
            valid=np.where((0<=col)&(col<tw)&(0<=row)&(row<th)&np.isfinite(top))[0]
            alpha=tex[row[valid],col[valid],3]
            cover_rgba[valid[alpha>0]] = tex[row[valid[alpha>0]],col[valid[alpha>0]]]
            behind[valid[alpha>0]]=True
            translucent[valid[(alpha>0)&(alpha<255)]]=True
        visible=floor>deck_height
        bad=np.flatnonzero(visible==behind)
        assert not len(bad),(uid,len(bad),[(int(x[k]),int(y[k]),floor[k],deck_height[k],behind[k]) for k in bad[:5]])
        total+=len(x);raised+=((floor>.061)&visible).sum();occluded+=behind.sum();fractional+=translucent.sum()
        if viewer_cases is not None and np.any(behind | (floor>.061)):
            checks = [[int(x[k]),int(y[k]),cover_rgba[k].tolist()] for k in np.where(behind|(floor>.061))[0]]
            viewer_cases.append(dict(glow=glow,offset=[ox,oy],deck=nearby,checks=checks,
                variants={glow["geometryKey"]:scene["geometryVariants"][glow["geometryKey"]]} if glow.get("geometryKey") else {}))
    print(glb.name,"checked",total,"source pixels,",int(raised),"raised and visible,",int(occluded),
          "behind later deck art, including",int(fractional),"behind fractional alpha")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene",type=Path)
    parser.add_argument("glbs",type=Path,nargs="+")
    args=parser.parse_args()
    for path in args.glbs:
        replay(args.scene,path)
