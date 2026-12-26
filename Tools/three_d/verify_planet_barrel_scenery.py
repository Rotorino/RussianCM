"""Check all barrel saves, conditional admission and the original lid art in exported geometry."""
from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_barrel_scenery as barrels
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from coverage import presentation_target
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def source_probes(pose):
    original=np.array(Image.open(barrels.SOURCE/f"barrels{pose}.png").convert("RGBA"))
    shell=np.array(Image.open(barrels.SOURCE/"barrels1.png").convert("RGBA"))[23:36,16:30]
    xy,rgba,heights=[],[],[]
    for kind,x,y,(l,t,r,b),length,yaw in barrels.POSES[pose]:
        for i in range(r-l):
            u=(i+.5)/(r-l)
            chord=math.sqrt(1-(2*u-1)**2)
            if kind=="upright":
                half=.225*chord
                top=max(t,math.floor((b+t-(b-t)*chord)/2))
                end=min(b,math.ceil((b+t+(b-t)*chord)/2))
                strip=original[top:end,l+i]
                if not strip[:,3].any():
                    strip=original[t:b,l+i]
                strip=strip[strip[:,3]>0]
                for j,color in enumerate(strip):
                    xy.append([x+.225*(2*u-1),-(y+half*(1-2*(j+.5)/len(strip)))])
                    rgba.append(color)
                    heights.append((length-.081,length+.001))
            else:
                # A longitudinal shell sample at each true source stripe.
                theta=math.radians(yaw)
                for j,color in enumerate(shell[:,int(u*shell.shape[1])]):
                    along=(length-.012)*(.5-(j+.5)/len(shell))
                    lateral=.196*(2*u-1)
                    xy.append([x+lateral*math.cos(theta)-along*math.sin(theta),
                               -(y+lateral*math.sin(theta)+along*math.cos(theta))])
                    rgba.append(color)
                    height=.196*(1+chord)
                    heights.append((height-.001,height+.001))
    return np.array(xy),np.array(rgba),np.array(heights)


def check_geometry(root,trace,state):
    pose=int(state.removeprefix("barrels"))
    if pose==1:
        height,_=trace(root,np.array([[.219,.226]]))
        assert abs(height[0]-.731)<.001
        return
    xy,paint,limits=source_probes(pose)
    height,actual=trace(root,xy)
    assert np.all((height>=limits[:,0]) & (height<=limits[:,1])),(state,"height")
    assert np.array_equal(actual,paint),(state,"source material")
    if pose in (3,5,6):
        assert np.any(height<limits[:,1]-.07)


def viewer_samples(models):
    cases=[]
    for model in models:
        roots,trace=placed_meshes(GLB_STAGE/(model["id"]+".glb"),standalone=True)
        coords=np.array([(x,y) for y in range(14,146,2) for x in range(14,146,2)])
        xy=(coords+.5-80)/112
        xy[:,1]*=-1
        root=roots[None]
        height,color=trace(root,xy)
        stable=np.isfinite(height)
        for dx,dy in ((-.49,-.49),(.49,-.49),(-.49,.49),(.49,.49)):
            h,c=trace(root,xy+np.array([dx,dy])/112)
            stable &= np.isclose(height,h) & (c==color).all(axis=1)
        samples=[[int(x),int(y),rgba.tolist()] for (x,y),rgba in zip(coords[stable],color[stable])]
        assert len(samples)>30,(model["id"],len(samples))
        cases.append(dict(id=model["id"],front=False,scale=1.4,samples=samples))
    return cases


def main():
    out=Path(gettempdir())/"cmu-barrel-review"
    out.mkdir(exist_ok=True)
    canonical=bm.WORLD_SOURCE/"garrison_machinery_debris.yml"
    models=bm.load_models(canonical,scene_model_ids={"CMU3DDecorBarrels"})+bm.load_models(barrels.MODELS)
    states={m["referenceState"]:m for m in models}
    for state,m in states.items():
        file=GLB_STAGE/(m["id"]+".glb")
        assert file.read_bytes()==bm.glb_bytes(m)
        roots,trace=placed_meshes(file,standalone=True)
        check_geometry(roots[None],trace,state)
    fixture=out/"catalog.json"
    choices=[dict(id=p,layer="body",rsi=barrels.RSI,states=sorted(states)) for p in barrels.PROTOS]
    fixture.write_text(json.dumps(dict(models=models,parents={"SalvageSpawnerBarrels":["DecorBarrels"]},trees=choices,
                                       fog=[],sourceCases=[])),encoding="utf8")
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    registry={p["id"]:p for p in inv["prototypes"]}
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={p:inventory.component_map(resolver.resolve(p)) for p in barrels.PROTOS}
    for p in barrels.PROTOS:
        assert presentation_target(registry[p],models)=="conditional-salvage-model"
        assert presentation_target(registry[p],models[:-1])!="conditional-salvage-model"
        assert defaults[p]["RandomSprite"]["available"]==[dict(body={s:"" for s in states})]
    counts=Counter()
    simulated=set()
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        if not re.search(rb"(?m)^- proto: (DecorBarrels|SalvageSpawnerBarrels)\r?$",path.read_bytes()):
            continue
        header,records=scene.read_map(path)
        targets={uid:r for uid,r in records.items() if r["prototype"] in barrels.PROTOS}
        grids={uid:r for uid,r in records.items() if {"MapGrid","Map"}.intersection(r["components"])}
        saved=scene.build_scene(header,{**grids,**targets},inv,models,defaults)
        rows={e["id"]:e for e in saved["instances"] if e["id"] in targets}
        assert rows.keys()==targets.keys()
        for uid,record in targets.items():
            p=record["prototype"]
            counts[p]+=1
            assert not {"Sprite","RandomSprite"}.intersection(record["components"])
            assert rows[uid]["modelId"] is None and rows[uid]["unsupportedState"]=="Random sprite selection is not saved"
            if p in simulated:
                continue
            simulated.add(p)
            posed={}
            for index,state in enumerate([*states,"unknown"]):
                key=max(records)+index+1
                copy=deepcopy(record)
                copy["id"]=key
                copy["components"]["RandomSprite"]={"selected":{"body":[state,None]}}
                posed[key]=copy
            region=scene.build_scene(header,{**grids,**posed},inv,models,defaults)
            region["map"]["path"]=str(path)
            region["tiles"]=[]
            region["instances"]=[e for e in region["instances"] if e["id"] in posed]
            assert len(region["instances"])==7
            for e in region["instances"]:
                state=posed[e["id"]]["components"]["RandomSprite"]["selected"]["body"][0]
                assert e["modelId"]==(states[state]["id"] if state in states else None)
            region["instances"]=[e for e in region["instances"] if e["modelId"]]
            for whole in (False,True):
                raw,_=export_region(region,models,[0,0,0],10000,False,False,whole_scene=whole)
                file=out/f"{p}-{whole}.glb"
                file.write_bytes(raw)
                roots,trace=placed_meshes(file)
                assert set(roots)=={e["id"] for e in region["instances"]}
                for e in region["instances"]:
                    check_geometry(roots[e["id"]],trace,e["referenceState"])
        print(path.stem,len(targets),flush=True)
    assert counts=={"DecorBarrels":49,"SalvageSpawnerBarrels":10}
    print(dict(counts),"unselected saves; all six runtime arrangements for both prototypes in both exports")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)


if __name__=="__main__":
    main()
