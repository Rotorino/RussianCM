"""Rebuild the fallen ore cart and the two wooden mine arrows from their N14 cave sprites."""
import argparse
from collections import Counter
import json
import re

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

RSI="CMU14/N14content/cave_decor.rsi"
SOURCE=RESOURCES/"Textures"/RSI
MODELS=bm.WORLD_SOURCE/"planet_mine_scenery.yml"
ART=MODELS.with_name("planet_mine_scenery_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetMineScenery"
BINDINGS={"minecart_fallen":("DecorMinecart","SalvageSpawnerMinecart"),
          "sign_left":("DecorSignLeftMine",),"sign_right":("DecorSignRightMine",)}


def pieces(state,pixels):
    painted=pixels[:,:,3]>0
    y,x=np.indices(painted.shape)
    if state.startswith("sign_"):
        arrow=painted & (y>=5) & (y<=11)
        shaft=painted & ~arrow
        # The shaft continues physically behind the signboard.
        support=shaft | (painted & (x>=13) & (x<19) & (y>=4) & (y<13))
        return [("wooden post",shaft,support,.065,.225),("carved arrow board",arrow,arrow,0,.077)]
    wheel=painted & (((x>=28)&(y>=8)&(y<=13))|((x>=27)&(y>=20)&(y<=25)))
    palette=pixels[:,:,:3].astype(int)
    ore=painted & ~wheel & (palette[:,:,0]-palette[:,:,2]>=18)
    # Dark outline pixels on the left also trace the spilled ore. The remaining
    # gray source bands describe the open steel rim, bin and nearer end panel.
    ore|=painted & (x<15)&(y>=8)&(palette[:,:,0]<38)
    metal=painted & ~ore & ~wheel
    rim=metal & (y<8) & (x<19)
    panel=metal & (y>=20)
    tub=metal & ~rim & ~panel
    front=ore & ((y>=20)|((x<8)&(y>=16)))
    middle=ore & ~front & (y>=12)
    rear=ore & ~front & ~middle
    return [("wheel ends",wheel,wheel,.22,.41),("far rim",rim,rim,.28,.43),
            ("rear ore",rear,rear,.20,.36),("bin side",tub,tub,.105,.32),
            ("spilled ore",middle,middle,.095,.24),("near end panel",panel,panel,.045,.135),
            ("fallen ore",front,front,0,.14)]


def main(check):
    states={p:s for s,ps in BINDINGS.items() for p in ps}
    counts=Counter()
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        for g in re.finditer(rb"(?ms)^- proto: (DecorMinecart|SalvageSpawnerMinecart|DecorSignLeftMine|DecorSignRightMine)\r?\n(.*?)(?=^- proto:|\Z)",path.read_bytes()):
            counts[g[1].decode()]+=g[2].count(b"  - uid: ")
            assert b"    - type: Sprite" not in g[2],path
    assert counts==dict(DecorMinecart=5,SalvageSpawnerMinecart=5,DecorSignLeftMine=4,DecorSignRightMine=5)
    others=[p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (ART,MODELS)]
    occupied={int(s) for raw in others for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    for proto in states:
        assert not any(re.search(rb"(?m)^  - "+proto.encode()+rb"\r?$",raw) for raw in others),proto
    meta=json.loads((SOURCE/"meta.json").read_bytes())
    models,art=[],[]
    for state,refs in BINDINGS.items():
        assert next(s for s in meta["states"] if s["name"]==state)=={"name":state}
        pixels=np.array(Image.open(SOURCE/(state+".png")).convert("RGBA"))
        assert pixels.shape==(32,32,4) and set(np.unique(pixels[:,:,3]))=={0,255}
        bottom=int(np.where(pixels[:,:,3])[0].max()+1)
        foot=(16-bottom)/32
        groups=pieces(state,pixels)
        assert np.array_equal(sum(mask.astype(int) for _,mask,_,_,_ in groups),pixels[:,:,3]>0)
        parts=[]
        for name,mask,body,near,far in groups:
            yy,xx=np.where(mask)
            l,t,r,b=map(int,(xx.min(),yy.min(),xx.max()+1,yy.max()+1))
            skin=pixels.copy()
            skin[~mask]=0
            slot=33920+len(art)
            assert slot not in occupied and slot<=36863
            sid=f"CMU3DPlanetMineSurface{slot}"
            path=TEXTURES/(sid+".png")
            emit(path,bm.surfaces.png_bytes(Image.fromarray(skin[t:b,l:r])),check)
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+path.relative_to(RESOURCES).as_posix()))
            colors=sorted(map(tuple,pixels[mask,:3]),key=lambda c:sum(map(int,c)))
            side="#"+bytes(colors[len(colors)//2]).hex().upper()
            for i,(rect,_) in enumerate(rectangles(body.astype(int))):
                x0,y0,x1,y1=rect
                parts.append(dict(label=f"{name} section {i+1}",
                    min=vec((x0/32-.5,foot+near+.001,(bottom-y1)/32)),
                    max=vec((x1/32-.5,foot+far,(bottom-y0)/32)),color=side))
            parts.append(patch(name+" original face",(l/32-.5,foot+near,(bottom-b)/32),
                               (r/32-.5,foot+near+.001,(bottom-t)/32),sid,"XZ","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+refs[0],referencePrototype=refs[0],sourcePrototypes=list(refs),
            referenceRsi=RSI,referenceState=state,label=state.replace("_"," "),status="draft",useEntityRotation=False,parts=parts))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in bm.load_models(MODELS):
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(m),check)
    print(dict(counts),len(art),"surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
