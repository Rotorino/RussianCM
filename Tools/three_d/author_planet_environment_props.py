"""Build floor lattices, glowshroom clusters, and the eight source views of the saved flamingo prop."""
import argparse
from functools import lru_cache
import json
import re

from PIL import Image
import yaml

import build_models as bm
import inventory
from author_planet_terrain_flora import RESOURCES, emit, patch

OUTPUT=bm.WORLD_SOURCE/"planet_environment_props.yml"
ART=OUTPUT.with_name("planet_environment_props_art.yml")
TEXTURES=RESOURCES/"Textures/CMU14/ThreeD/PlanetEnvironmentProps"
FLAMINGO_RSI="CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi"


def main(check):
    taken={int(n) for path in bm.WORLD_SOURCE.glob("*.yml") if path!=ART
           for n in re.findall(rb"(?m)^  atlasIndex: (\d+)",path.read_bytes())}
    models,art,credits=[],[],[]
    images={}

    @lru_cache(maxsize=None)
    def source(rsi):
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/"meta.json").read_text(encoding="utf8"))
        credits.append(f"{rsi} ({meta['license']})\n{meta['copyright']}")
        return folder,{s["name"]:s for s in meta["states"]}

    def surface(img):
        key=(img.size,img.tobytes())
        if key in images:
            return images[key]
        index=33450+len(art)
        assert index not in taken and index<=36863
        uid=f"CMU3DPlanetEnvironmentalSurface{index}"
        file=TEXTURES/(uid+".png")
        emit(file,bm.surfaces.png_bytes(img),check)
        art.append(dict(type="cmu3DSurface",id=uid,atlasIndex=index,texture="/"+file.relative_to(RESOURCES).as_posix()))
        images[key]=uid
        return uid

    for uid,rsi,state in (("RMCGlowshroom","_RMC14/Structures/glowshroom.rsi","glowshroomf"),
            ("RMCPlanterBox","_RMC14/Structures/Furniture/planter_box.rsi","planter_box"),
            ("RMCSoilNet","_RMC14/Structures/Furniture/planter_box.rsi","soil_grid")):
        folder,states=source(rsi)
        img=Image.open(folder/(state+".png")).convert("RGBA")
        assert img.size==(32,32) and "delays" not in states[state]
        parts=[]
        proof=Image.new("RGBA",img.size)
        # Each top face samples the corresponding source rectangle. Nothing backs the lattice holes.
        for y in range(0,32,4):
            for x in range(0,32,4):
                block=img.crop((x,y,x+4,y+4))
                bounds=block.getbbox()
                if not bounds:
                    continue
                section=block.crop(bounds)
                l,t,r,b=bounds
                l+=x; r+=x; t+=y; b+=y
                proof.alpha_composite(section,(l,t))
                if uid=="RMCGlowshroom":
                    intensity=max(max(pixel[:3]) for pixel in section.getdata() if pixel[3])
                    height=.035+.14*intensity/255
                else:
                    rim=min(x,y,28-x,28-y)==0
                    height=(.13 if rim else .05) if uid=="RMCPlanterBox" else (.058 if rim else .035)
                part = patch("cap and stem" if uid=="RMCGlowshroom" else "lattice section",
                    (l/32-.5,.5-b/32,.005),(r/32-.5,.5-t/32,height),surface(section),"XY","#FFFFFF")
                if uid == "RMCGlowshroom":
                    part["unshaded"] = True
                parts.append(part)
        assert proof.tobytes()==img.tobytes() or all(a==b or a[3]==b[3]==0 for a,b in zip(proof.getdata(),img.getdata()))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+uid,label=uid,status="draft",sourcePrototypes=[uid],
            referencePrototype=uid,referenceRsi=rsi,referenceState=state,parts=parts))
    folder,states=source(FLAMINGO_RSI)
    assert states["flamingo"]["directions"]==8
    sheet=Image.open(folder/"flamingo.png").convert("RGBA")
    ids=["CMU3DPlanetFlamingo"+d for d in ("South","North","East","West","SouthEast","SouthWest","NorthEast","NorthWest")]
    for d,uid in enumerate(ids):
        x=d%(sheet.width//32)*32
        y=d//(sheet.width//32)*32
        img=sheet.crop((x,y,x+32,y+32))
        models.append(dict(type="cmu3DModel",id=uid,label="Garden flamingo",status="draft",
            sourcePrototypes=[],referencePrototype="RMCPlanter",referenceRsi=FLAMINGO_RSI,referenceState="flamingo",
            referenceDirection=d,sourceDirections=8,directionalModels=ids,
            parts=[patch("flamingo silhouette",(-.5,-.008,0),(.5,.008,1),surface(img),"XZ","#FFFFFF")]))
    # These are fixed, single-layer entity decals. The map prototypes select the frame and tint.
    placed=set()
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        placed.update(uid.decode() for uid in re.findall(rb"(?m)^- proto: (CMUHunterShip\w*ObjEffectDecal\w+)\r?$",path.read_bytes()))
    kinds,_,_=inventory.load_prototypes(bm.ROOT,include_art=False)
    resolver=inventory.Resolver(kinds["entity"])
    # The unshifted east frame belongs to author_planet_charon_decals. Keep existing atlas IDs stable.
    placed.discard("CMUHunterShipObjEffectDecalStrataDecalsGrimeGrime3Grime3East")
    for uid in sorted(placed):
        sprite=inventory.component_map(resolver.resolve(uid))["Sprite"]
        layer,=sprite["layers"]
        assert sprite["noRot"] and sprite["enableOverrideDir"]
        rsi=sprite["sprite"]
        folder,states=source(rsi)
        state=str(layer["state"])
        count=states[state].get("directions",1)
        direction=("South","North","East","West").index(sprite["overrideDir"]) if count>1 else 0
        assert count in (1,4) and "delays" not in states[state]
        sheet=Image.open(folder/(state+".png")).convert("RGBA")
        w,h=json.loads((folder/"meta.json").read_text())["size"].values()
        x,y=direction%(sheet.width//w)*w,direction//(sheet.width//w)*h
        img=sheet.crop((x,y,x+w,y+h))
        tint=layer.get("color","#FFFFFF")
        ox,oy=map(float,sprite.get("offset","0,0").split(","))
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+uid,label=resolver.resolve(uid).get("name",uid),
            status="draft",sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,referenceState=state,
            referenceDirection=direction,sourceDirections=count,referenceTint=tint,
            parts=[patch("ground decal",(ox-w/64,oy-h/64,.011),(ox+w/64,oy+h/64,.012),surface(img),"XY",tint)]))
    for name,rsi,state in (("Shards","CMU14/HunterShip/effects/effects.rsi","shards"),
            ("Blood","CMU14/HunterShip/effects/blood.rsi","mfloor1"),("Default","Fluids/puddle.rsi","splat0")):
        folder,states=source(rsi)
        img=Image.open(folder/(state+".png")).convert("RGBA")
        assert img.size==(32,32)
        models.append(dict(type="cmu3DModel",id="CMU3DPlanetSavedPuddle"+name,label="Saved puddle "+state,
            status="draft",sourcePrototypes=[],referencePrototype="PuddleSmear",referenceRsi=rsi,referenceState=state,
            referenceTint="#FFFFFF80",parts=[patch("saved puddle sprite",(-.5,-.5,.013),(.5,.5,.014),surface(img),"XY","#FFFFFF80")]))
    for uid in ("CMUYautjaHumanButcheredRemains", "CMUYautjaXenoButcheredRemains"):
        sprite = inventory.component_map(resolver.resolve(uid))["Sprite"]
        rsi, state = sprite["sprite"], sprite["state"]
        folder, states = source(rsi)
        assert sprite["drawdepth"] == "FloorObjects" and states[state] == {"name":state}
        with Image.open(folder/(state+".png")) as image:
            assert image.size == (32,32)
            part = patch("remains",(-.5,-.5,.011),(.5,.5,.012),surface(image.convert("RGBA")),"XY","#FFFFFF")
        models.append(dict(type="cmu3DModel",id="CMU3DPlanet"+uid,label=resolver.resolve(uid)["name"],
            status="draft",sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,referenceState=state,
            parts=[part]))
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    emit(OUTPUT,yaml.safe_dump(models,sort_keys=False).encode(),check)
    for model in models:
        emit(bm.OUTPUT/(model["id"]+".glb"),bm.glb_bytes(bm.validate_model(model)),check)
    emit(TEXTURES/"LICENSE.txt",("\n\n".join(credits)+"\n").encode(),check)
    print(f"{len(models)} models, {len(art)} source surfaces")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
