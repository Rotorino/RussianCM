"""Build both floating root-lattice frames, including the original translucent water shadows."""
import argparse
import json
import re
from copy import deepcopy

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_planet_terrain_flora import RESOURCES, emit, patch, vec

PROTO="RMCHydroponicsLattice"
RSI="_RMC14/Structures/Machines/hydro_tray.rsi"
STATE="hydro_tray"
MODELS=bm.WORLD_SOURCE/"planet_hydro_lattice.yml"
ART=MODELS.with_name("planet_hydro_lattice_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetHydroLattice"


def main(check):
    source=bm.resource_file(RSI)
    meta=json.loads((source/"meta.json").read_bytes())
    state,=meta["states"]
    assert state=={"name":STATE,"delays":[[.9,1.3]]}
    others=[p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (MODELS,ART)]
    assert not any(re.search(rb"(?m)^  - RMCHydroponicsLattice\r?$",raw) for raw in others)
    used={int(slot) for raw in others for slot in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    sheet=np.array(Image.open(source/(STATE+".png")).convert("RGBA"))
    assert sheet.shape==(64,32,4)
    frames,art=[],[]
    yy,xx=np.mgrid[:32,:32]
    for frame,pixels in enumerate(np.split(sheet,2)):
        parts=[]
        opaque=pixels[:,:,3]==255
        floats=opaque & ((yy<8)|(yy>=25))
        mesh=opaque & (yy>=9+frame) & (yy<=21+frame) & (xx>=6) & (xx<25)
        stays=opaque & ~floats & ~mesh
        shadow=(pixels[:,:,3]>0)&~opaque
        groups=[("Water shadow",shadow,.006),("Connecting stays",stays,.070),("Root lattice",mesh,.095)]
        # The broad center of each pontoon stands proud of its rolled edges.
        row=(yy-1-frame)%24
        crown=floats & (row>=2)&(row<=4)
        groups.extend([("Pontoon shoulders",floats & ~crown,.114),("Pontoon crowns",crown,.142)])
        assert np.array_equal(sum(mask.astype(int) for _,mask,_ in groups),pixels[:,:,3]>0)
        for name,mask,height in groups:
            skin=pixels.copy()
            skin[~mask]=0
            sid=f"CMU3DPlanetLatticeSurface{34380+len(art)}"
            slot=34380+len(art)
            assert slot not in used
            file=TEXTURES/(sid+".png")
            emit(file,bm.surfaces.png_bytes(Image.fromarray(skin)),check)
            art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            if name!="Water shadow":
                for (x0,y0,x1,y1),_ in rectangles(mask.astype(int)):
                    # Openings between the root bars remain clear down to the water.
                    base=.055 if name=="Root lattice" else .032 if name=="Connecting stays" else .012
                    shade="#"+bytes(pixels[y0,x0,:3]).hex().upper()
                    parts.append(dict(label=name,min=vec((x0/32-.5,.5-y1/32,base)),
                                      max=vec((x1/32-.5,.5-y0/32,height-.001)),color=shade))
            parts.append(patch(name+" original face",(-.5,-.5,height-.001),(.5,.5,height),sid,"XY","#FFFFFF"))
        frames.append(dict(parts=parts))
    model=dict(type="cmu3DModel",id="CMU3DPlanetHydroponicsLattice",label="Floating root lattice and twin pontoons",
               status="draft",referencePrototype=PROTO,sourcePrototypes=[PROTO],referenceRsi=RSI,referenceState=STATE,
               sourceDirections=1,sourceSpriteOffset="0,0",sourceSpriteRotates=True,useEntityRotation=True,
               parts=deepcopy(frames[0]["parts"]),spriteStates={STATE:dict(frames=frames,delays=state["delays"][0])})
    emit(MODELS,yaml.safe_dump([model],sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt",f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    model,=bm.load_models(MODELS)
    emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(model),check)
    print("2 source frames",len(art),"source skins")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
