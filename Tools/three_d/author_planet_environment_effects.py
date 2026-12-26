"""Source-owned environmental effects on thin volumes: silk, cover and shallow water."""
import argparse
from copy import deepcopy
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_planet_terrain_flora import RESOURCES, emit, patch
from layout import corner_parts

OUTPUT=bm.WORLD_SOURCE/"planet_environment_effects.yml"
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetEffects"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    models,art,unique,credits=[],[],{},set()
    occupied={int(i) for f in bm.WORLD_SOURCE.glob("*.yml") if f!=OUTPUT
              for i in re.findall(rb"(?m)^  atlasIndex: (\d+)",f.read_bytes())}
    def surface(image):
        key=image.size,image.tobytes()
        if key not in unique:
            slot=32000+len(art)
            assert slot not in occupied and slot<33000
            uid=f"CMU3DPlanetEffectSurface{slot}"
            file=TEXTURES/(uid+".png")
            emit(file,bm.surfaces.png_bytes(image),args.check)
            art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=slot,texture="/"+file.relative_to(RESOURCES).as_posix()))
            unique[key]=uid
        return unique[key]
    def source(rsi):
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/"meta.json").read_text(encoding="utf8"))
        credits.add(f"{rsi} ({meta['license']})\n{meta['copyright']}")
        return folder,{r["name"]:r for r in meta["states"]}
    def model(uid,rsi,state,parts):
        return dict(type="cmu3DModel",id="CMU3DPlanet"+uid,label=uid,status="draft",sourcePrototypes=[uid],
                    referencePrototype=uid,referenceRsi=rsi,referenceState=state,sourceDirections=1,parts=parts)

    # Ground webs are four independently selected original corner states.
    rsi="Structures/floor_web.rsi"
    folder,states=source(rsi)
    rects=((16,16,32,32),(0,0,16,16),(16,0,32,16),(0,16,16,32))
    slots=[];source_frames={};artwork={}
    for state in range(8):
        name=f"web_{state}"; assert states[name]["directions"]==4 and "delays" not in states[name]
        sheet=Image.open(folder/(name+".png")).convert("RGBA")
        for i,rect in enumerate(rects):
            x,y=i%2*32,i//2*32
            frame=sheet.crop((x,y,x+32,y+32))
            crop=frame.crop(rect)
            assert crop.getbbox()
            asset=surface(crop);slots.append(asset);artwork[asset]=crop;source_frames[state,i]=frame
    parts=[]
    for name,d in (("southeast",0),("northeast",2),("northwest",1),("southwest",3)):
        l,t,r,b=rects[d]
        parts.append(patch(name+" web",(l/32-.5,.5-b/32,.017),(r/32-.5,.5-t/32,.021),slots[d],"XY","#FFFFFFDD"))
    web=model("SpiderWeb",rsi,"full",parts)
    web.update(cornerSurfaces=slots,referenceTint="#FFFFFFDD",bakedSpriteTint="#FFFFFFDD")
    for mask in range(256):
        original,actual=Image.new("RGBA",(32,32)),Image.new("RGBA",(32,32))
        n,s,e,w,ne,se,sw,nw=[int(bool(mask & 1<<i)) for i in range(8)]
        for p,d,state in zip(corner_parts(web,mask),(0,2,1,3),(e+2*se+4*s,n+2*ne+4*e,w+2*nw+4*n,s+2*sw+4*w)):
            original.alpha_composite(source_frames[state,d])
            actual.alpha_composite(artwork[p["surface"]],rects[d][:2])
        assert actual.tobytes()==original.tobytes()
    models.append(web)
    for uid,rsi,state in (("Cobweb1","Structures/Decoration/cobweb.rsi","cobweb1"),
                          ("Cobweb2","Structures/Decoration/cobweb.rsi","cobweb2"),
                          ("RMCWaterCover","_RMC14/Structures/water_cover.rsi","icon"),
                          ("CMUHunterShipOverlayGroundMapSeashallowSouth","CMU14/HunterShip/turf/ground_map.rsi","seashallow")):
        folder,states=source(rsi);spec=states[state]
        assert spec.get("directions",1)==1
        delays=spec.get("delays",[[1.]])[0]
        sheet=Image.open(folder/(state+".png")).convert("RGBA")
        frames=[];overhead=uid.startswith("Cobweb")
        for i in range(len(delays)):
            cols=sheet.width//32;x,y=i%cols*32,i//cols*32
            image=sheet.crop((x,y,x+32,y+32))
            parts=[]
            if overhead:
                # The sag is deliberately shallow. Source pixels remain in their
                # original projected positions and keep their translucent silk.
                for j in range(4):
                    crop=image.crop((0,j*8,32,j*8+8))
                    if crop.getbbox():
                        z=1.80- (.07 if j in (1,2) else 0)
                        parts.append(patch(f"web span {j+1}",(-.5,.25-j*.25,z),(.5,.5-j*.25,z+.006),
                                           surface(crop),"XY","#FFFFFF"))
            else:
                parts.append(patch("ground surface",(-.5,-.5,.013),(.5,.5,.017),surface(image),"XY","#FFFFFF"))
            assert parts
            frames.append(dict(parts=parts))
        m=model(uid,rsi,state,deepcopy(frames[0]["parts"]))
        if len(frames)>1:
            m.update(spriteStates={state:dict(frames=frames,delays=delays)},sourceSpriteOffset="0,0",
                     sourceSpriteRotates=True,useEntityRotation=True)
        models.append(m)
    emit(OUTPUT,yaml.safe_dump(art+models,sort_keys=False,width=110).encode(),args.check)
    for m in models:
        checked=bm.validate_model(m)
        emit(bm.OUTPUT/(m["id"]+".glb"),bm.glb_bytes(checked),args.check)
    emit(TEXTURES/"LICENSE.txt",("\n\n".join(sorted(credits))+"\nSource frames retained; elevations and web sag inferred.\n").encode(),args.check)
    print(f"{len(models)} effects, {len(art)} surfaces, 256 exact web masks")


if __name__=="__main__":
    main()
