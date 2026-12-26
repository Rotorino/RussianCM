"""Replay the two mapped stock carpets against their eight anchored IconSmooth neighbors."""
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_smooth_carpets as rugs
from author_planet_terrain_flora import RESOURCES
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def main():
    out=Path(gettempdir())/"cmu-smooth-carpet-review"
    out.mkdir(exist_ok=True)
    models=bm.load_models(rugs.MODELS)
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={}
    counts=Counter()
    cases={}
    viewer={}
    yy,xx=np.mgrid[:32,:32]
    xy=np.stack(((xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32),axis=1)
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        raw=path.read_bytes().replace(b"\r\n",b"\n")
        if not any(b"- proto: "+p.encode()+b"\n" in raw for p in rugs.COLORS):
            continue
        header,records=scene.read_map(path,inv.get("mapPrototypeMigrations"))
        targets={uid for uid,r in records.items() if r["prototype"] in rugs.COLORS}
        grids={uid for uid,r in records.items() if "MapGrid" in r["components"] or "Map" in r["components"]}
        cells=set()
        selected={uid:records[uid] for uid in grids}
        positions={}
        nearby=set()
        for uid in targets:
            xf=records[uid]["components"]["Transform"]
            x,y=scene.finite_vector(xf["pos"])
            nearby.update((int(xf["parent"]),math.floor(x)+dx,math.floor(y)+dy)
                          for dx in (-1,0,1) for dy in (-1,0,1))
        for uid,r in records.items():
            proto=r["prototype"]
            saved_xf=r["components"].get("Transform",{})
            if not proto or not str(saved_xf.get("parent")).isdecimal():
                continue
            x,y=scene.finite_vector(saved_xf.get("pos","0,0"))
            cell=(int(saved_xf["parent"]),math.floor(x),math.floor(y))
            if cell not in nearby:
                continue
            if proto not in defaults:
                defaults[proto]=inventory.component_map(resolver.resolve(proto))
            comps=defaults[proto]
            smooth={**comps.get("IconSmooth",{}),**r["components"].get("IconSmooth",{})}
            xf={**comps.get("Transform",{}),**r["components"].get("Transform",{})}
            if (smooth.get("key")!="full" or not smooth.get("enabled",True) or not xf.get("anchored",False)
                    or "IconSmooth" in r.get("missingComponents",[]) or int(xf.get("parent",0)) not in grids):
                continue
            cells.add(cell)
            selected[uid]=r
            if uid in targets:
                positions[uid]=cell
        assert positions.keys()==targets
        region=scene.build_scene(header,selected,inv,models,defaults)
        region["map"]["path"]=str(path)
        region["tiles"]=[]
        region["instances"]=[e for e in region["instances"] if e["id"] in targets]
        expected={}
        for e in region["instances"]:
            uid=e["id"]
            grid,x,y=positions[uid]
            def adjacent(dx,dy):
                return int((grid,x+dx,y+dy) in cells)
            n,ne,east,se,s,sw,w,nw=[adjacent(dx,dy) for dx,dy in ((0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1))]
            world=[east+2*se+4*s,n+2*ne+4*east,w+2*nw+4*n,s+2*sw+4*w]
            mask=n+2*s+4*east+8*w+16*ne+32*se+64*sw+128*nw
            assert e["matchKind"]=="exact" and e["cornerStates"]==world and e["connectionMask"]==mask
            cases[mask]=world
            # The stock system exchanges opposite local corner states at a
            # half turn. Each layer then reads the opposite RSI direction.
            half=round(e["yaw"]/math.pi)%2
            assert abs(e["yaw"]/math.pi-round(e["yaw"]/math.pi))<1e-6
            local=world[2:]+world[:2] if half else world
            dirs=(1,3,0,2) if half else (0,2,1,3)
            image=Image.new("RGBA",(32,32))
            source=bm.resource_file(defaults[e["prototype"]]["Sprite"]["sprite"])
            for state,d in zip(local,dirs):
                sheet=Image.open(source/f"carpet_{state}.png").convert("RGBA")
                sx,sy=d%2*32,d//2*32
                frame=sheet.crop((sx,sy,sx+32,sy+32))
                image.alpha_composite(frame)
            expected[uid]=np.asarray(image)
            key=e["geometryKey"]
            if key not in viewer:
                samples=[[64+ix,95-iy,image.getpixel((ix,iy))] for iy in range(32) for ix in range(32)]
                viewer[key]=dict(id=e["modelId"],front=False,parts=region["geometryVariants"][key],samples=samples)
            counts[e["prototype"],half]+=1
        for whole in (False,True):
            raw,_=export_region(region,models,[0,0,0],10000,False,False,whole_scene=whole)
            file=out/f"{path.stem}-{whole}.glb"
            file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            assert roots.keys()==targets
            for uid in targets:
                height,paint=trace(roots[uid],xy)
                assert np.allclose(height,.012) and np.array_equal(paint.reshape(32,32,4),expected[uid]),(path,uid)
    assert counts=={("Carpet",1):28,("CarpetBlack",0):9},counts
    fixture=out/"catalog.json"
    (out/"viewer.json").write_text(json.dumps(list(viewer.values())),encoding="utf8")
    fixture.write_text(json.dumps(dict(models=models,parents={},staticModels=True,cornerMasks=cases)),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    print(dict(counts),len(cases),"distinct saved neighbor masks, both placed exports")


if __name__=="__main__":
    main()
