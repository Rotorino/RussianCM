"""Build stock red and black carpet quadrants from all eight original CornerFill states."""
import argparse
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch

MODELS=bm.WORLD_SOURCE/"planet_smooth_carpets.yml"
ART=MODELS.with_name("planet_smooth_carpets_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetSmoothCarpets"
COLORS={"Carpet":"red","CarpetBlack":"black"}
RECTS=((16,16,32,32),(0,0,16,16),(16,0,32,16),(0,16,16,32))


def main(check):
    others=[p.read_bytes() for p in bm.WORLD_SOURCE.rglob("*.yml") if p not in (MODELS,ART)]
    occupied={int(s) for raw in others for s in re.findall(rb"(?m)^  atlasIndex: (\d+)",raw)}
    models,art,attribution=[],[],[]
    for proto,color in COLORS.items():
        assert not any(re.search(rb"(?m)^  - "+proto.encode()+rb"\r?$",raw) for raw in others)
        path=f"Structures/Furniture/Carpets/{color}_carpet.rsi"
        source=bm.resource_file(path)
        meta=json.loads((source/"meta.json").read_bytes())
        attribution.append(f"{path} ({meta['license']})\n{meta['copyright']}\n")
        unique,slots={},[]
        isolated=Image.new("RGBA",(32,32))
        for index in range(8):
            state=f"carpet_{index}"
            assert {"name":state,"directions":4} in meta["states"]
            sheet=Image.open(source/(state+".png")).convert("RGBA")
            for direction,rect in enumerate(RECTS):
                x,y=direction%2*32,direction//2*32
                frame=sheet.crop((x,y,x+32,y+32))
                assert frame.getbbox()==rect
                tile=frame.crop(rect)
                assert tile.getchannel("A").getextrema()==(255,255)
                if not index:
                    isolated.paste(tile,rect)
                data=bm.surfaces.png_bytes(tile)
                if data not in unique:
                    slot=34330+len(art)
                    assert slot not in occupied and slot<=36863
                    sid=f"CMU3DPlanetCarpetQuadrant{slot}"
                    texture=TEXTURES/(sid+".png")
                    emit(texture,data,check)
                    unique[data]=sid
                    art.append(dict(type="cmu3DSurface",id=sid,atlasIndex=slot,texture="/"+texture.relative_to(RESOURCES).as_posix()))
                slots.append(unique[data])
        reference=TEXTURES/(color+".rsi")
        emit(reference/"isolated.png",bm.surfaces.png_bytes(isolated),check)
        emit(reference/"meta.json",(json.dumps({**meta,"states":[{"name":"isolated"}]},indent=2)+"\n").encode(),check)
        parts=[]
        for label,d in (("SE",0),("NE",2),("NW",1),("SW",3)):
            l,t,r,b=RECTS[d]
            parts.append(patch(label+" carpet quadrant",(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,.012),slots[d],"XY","#FFFFFF"))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+color.title()+"ConnectedCarpet",label=f"{color.title()} connected carpet",
                           status="draft",sourcePrototypes=[proto],referencePrototype=proto,referenceState="isolated",
                           referenceRsi=reference.relative_to(RESOURCES/"Textures").as_posix(),cornerSurfaces=slots,parts=parts))
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(TEXTURES/"LICENSE.txt","\n".join(attribution).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in bm.load_models(MODELS):
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(m),check)
    print(len(models),"connected carpets,",len(art),"unique source quadrants")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
