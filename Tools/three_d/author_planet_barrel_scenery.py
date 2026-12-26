"""Rebuild the five alternate N14 barrel arrangements with their original rust, ends and lids."""
import argparse
import json
import math
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_planet_floor_litter import RSI, SOURCE
from author_planet_terrain_flora import RESOURCES, emit, patch

MODELS=bm.WORLD_SOURCE/"planet_barrel_scenery.yml"
ART=MODELS.with_name("planet_barrel_scenery_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetBarrels"
PROTOS=["DecorBarrels","SalvageSpawnerBarrels"]

# Each tuple identifies a visible drum, its floor center, its source lid/end
# rectangle and its height or axial length. Angles describe fallen drum axes.
# The two views with opposing fallen drums have different end/lid artwork.
POSES={
    2:[("upright",-.22,.19,(1,8,17,18),.68,0),("fallen",.12,-.20,(5,29,17,39),.61,-58)],
    3:[("upright",-.21,.20,(2,8,18,18),.68,0),("upright",.21,-.16,(15,15,31,25),.68,0)],
    4:[("upright",-.22,.19,(1,9,17,19),.68,0),("fallen",.15,-.19,(6,24,19,39),.61,-52)],
    5:[("upright",.22,.19,(16,8,31,18),.66,0),("fallen",-.15,-.19,(15,28,27,38),.61,58)],
    6:[("upright",-.23,.20,(1,8,17,18),.68,0),("upright",.13,-.20,(11,22,27,31),.46,0)],
}


def main(check):
    meta=json.loads((SOURCE/"meta.json").read_bytes())
    occupied={int(s) for path in bm.WORLD_SOURCE.rglob("*.yml") if path!=ART
              for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",path.read_bytes())}
    art,skins=[],{}

    def surface(pixels):
        data=bm.surfaces.png_bytes(Image.fromarray(pixels))
        if data not in skins:
            slot=34100+len(skins)
            assert slot not in occupied and slot<=36863
            sid=f"CMU3DPlanetBarrelSurface{slot}"
            path=TEXTURES/(sid+".png")
            emit(path,data,check)
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            skins[data]=sid
        return skins[data]

    # The forward drum in barrels1 exposes an uninterrupted wall from the
    # upper rolled lip to the bottom hoop. Reuse it on occluded drum sides.
    first=np.array(Image.open(SOURCE/"barrels1.png").convert("RGBA"))
    wall=first[23:36,16:30]
    assert np.all(wall[:,:,3]==255)
    models=[]
    for pose,drums in POSES.items():
        state=f"barrels{pose}"
        assert {"name":state} in meta["states"]
        pixels=np.array(Image.open(SOURCE/(state+".png")).convert("RGBA"))
        parts=[]
        for drum,(kind,cx,cy,(l,t,r,b),length,yaw) in enumerate(drums):
            upright=kind=="upright"
            open_end=(pose,drum) in ((3,0),(5,0),(6,1))
            radius=.225 if upright else .196
            angle=math.radians(yaw)
            def box(label,low,high,sid,axis):
                x,y=(low[0]+high[0])/2,(low[1]+high[1])/2
                dx=cx+math.cos(angle)*x-math.sin(angle)*y-x
                dy=cy+math.sin(angle)*x+math.cos(angle)*y-y
                part=patch(kind+" drum "+label,(dx+low[0],dy+low[1],low[2]),
                           (dx+high[0],dy+high[1],high[2]),sid,axis,"#FFFFFF")
                if yaw:
                    part["yaw"]=yaw
                parts.append(part)
            for col in range(r-l):
                u=(col+.5)/(r-l)
                chord=math.sqrt(1-(2*u-1)**2)
                half=radius*chord
                left,right=radius*(2*col/(r-l)-1),radius*(2*(col+1)/(r-l)-1)
                # Project each source ellipse column onto the corresponding
                # circular chord, retaining the dents and the rusted openings.
                extent=(b-t)*chord/2
                row0=max(t,math.floor((t+b)/2-extent))
                row1=min(b,math.ceil((t+b)/2+extent))
                cap=pixels[row0:row1,l+col:l+col+1].copy()
                painted=np.flatnonzero(cap[:,0,3])
                if not len(painted):
                    # Bent end rims can sit off-center in their bounding box.
                    cap=pixels[t:b,l+col:l+col+1].copy()
                    painted=np.flatnonzero(cap[:,0,3])
                assert len(painted),(state,kind,col)
                cap=cap[painted[0]:painted[-1]+1]
                assert np.all(cap[:,:,3]==255)
                wall_col=int(u*wall.shape[1])
                strip=wall[:,wall_col:wall_col+1]
                if upright:
                    base=length-(.085 if open_end else .006)
                    box("hooped shell",(left,-half,0),(right,half,base),surface(strip),"XZ")
                    dark=np.flatnonzero(cap[:,0,0]<=52)
                    hollow=open_end and .14<u<.86 and len(dark)>0 and len(cap)>2
                    if hollow:
                        a=max(1,int(dark[0]))
                        z=min(len(cap)-1,int(dark[-1])+1)
                        hollow=a<z
                    bands=[(0,len(cap),length,"lid")]
                    if hollow:
                        bands=[(0,a,length,"back rim"),(a,z,base+.005,"recessed interior"),(z,len(cap),length,"front rim")]
                    for top,bottom,height,name in bands:
                        box(name,(left,half-2*half*bottom/len(cap),base),
                            (right,half-2*half*top/len(cap),height),surface(cap[top:bottom]),"XY")
                else:
                    z0,z1=radius-half,radius+half
                    box("hooped shell",(left,-length/2+.006,z0),(right,length/2-.006,z1),surface(strip),"XY")
                    for end in (-length/2,length/2-.006):
                        box("rolled end",(left,end,z0),(right,end+.006,z1),surface(cap),"XZ")
        models.append(dict(type="cmu3DModel",id=f"CMU3DPlanetBarrels{pose}",status="draft",
                           label=f"Rusted drum arrangement {pose}",referencePrototype="DecorBarrels",
                           referenceRsi=RSI,referenceState=state,randomSpritePrototypes=PROTOS,
                           randomSpriteLayer="body",parts=parts))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for model in bm.load_models(MODELS):
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print(len(models),"alternate arrangements,",len(art),"unique surface strips")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
