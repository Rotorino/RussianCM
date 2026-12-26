"""Check the original scrap pixels at their actual map angles and table heights."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_gauze_scraps as scraps
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene

NEIGHBORS = {"CMTableAlmayer","RMCTablePrison","RMCTablePrisonSoro","CMTableWoodenFancy",
             "RMCTablePrisonBrown","RMCPlatformKutjevoSM","Bedroll"}


def check():
    out=Path(gettempdir())/"cmu-gauze-scrap-review"
    out.mkdir(exist_ok=True)
    models=bm.load_models(scraps.MODELS)
    by={m["referencePrototype"]:m for m in models}
    library=list(models)
    for file in ("garrison_architecture.yml","garrison_folded_equipment.yml","garrison_models.yml","garrison_smallprop_supports.yml"):
        path=bm.WORLD_SOURCE/file
        rows=inventory.load_yaml(path.read_bytes())
        selected_ids={m["id"] for m in rows if NEIGHBORS.intersection(m.get("sourcePrototypes",[]))}
        library.extend(bm.load_models(path,scene_model_ids=selected_ids,parsed_files=[(path,rows)]))
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={p:inventory.component_map(resolver.resolve(p)) for p in by.keys()|NEIGHBORS}
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    pixels={}
    for p,m in by.items():
        sprite=defaults[p]["Sprite"]
        assert not sprite["noRot"] and sprite["state"]==m["referenceState"]
        assert (GLB_STAGE/(m["id"]+".glb")).read_bytes()==bm.glb_bytes(m)
        pixels[p]=np.array(Image.open(bm.resource_file(sprite["sprite"])/(sprite["state"]+".png")).convert("RGBA")).reshape(-1,4)
    fixture=out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=models,parents={},staticModels=True)),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    yy,xx=np.mgrid[:32,:32]
    xy=np.column_stack(((xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32))
    counts=Counter()
    raised=[]
    visible=0
    viewer=[]
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        if not re.search(scraps.PATTERN,path.read_bytes()):
            continue
        header,records=scene.read_map(path,inv.get("mapPrototypeMigrations"))
        targets={u:r for u,r in records.items() if r["prototype"] in by}
        selected={u:r for u,r in records.items() if u in targets or r["prototype"] in NEIGHBORS or {"Map","MapGrid"}.intersection(r["components"])}
        region=scene.build_scene(header,selected,inv,library,defaults)
        region["map"]["path"]=str(path)
        region["tiles"]=[]
        world=scene.WorldTransforms(records,defaults)
        supports={e["support"]["entity"] for e in region["instances"] if e["id"] in targets and e.get("support")}
        region["instances"]=[e for e in region["instances"] if e["id"] in targets or e["id"] in supports]
        for whole in (False,True):
            file=out/f"{path.stem}-{whole}.glb"
            raw,_=export_region(region,library,[0,0,0],10000,False,False,whole_scene=whole)
            file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            assert targets.keys()<=roots.keys()
            for e in region["instances"]:
                uid,p=e["id"],e["prototype"]
                if uid not in targets:
                    continue
                x,y,yaw,_=world.resolve(uid)
                c,s=np.cos(yaw),np.sin(yaw)
                assert e["matchKind"]=="exact" and e["modelId"]==by[p]["id"] and abs(e["renderYaw"]-yaw)<1e-6
                root=roots[uid]
                assert np.allclose(np.array(root["translation"])[[0,2]],[x,-y])
                z,color=trace(root,xy @ [[c,-s],[s,c]])
                expected=pixels[p]
                mask=expected[:,3]>0
                assert np.array_equal(np.isfinite(z),mask) and np.array_equal(color[mask],expected[mask]),(uid,p)
                if whole:
                    counts[p]+=1
                    visible+=int(mask.sum())
                    if root["translation"][1]>.03:
                        support=e["support"]
                        assert support["entity"] in roots and np.isclose(root["translation"][1],support["height"]+.002)
                        raised.append((path.stem,uid,round(root["translation"][1],3),support["entity"]))
                    if not any(w["id"]==p for w in viewer) and abs(yaw)<1e-6:
                        inst={**e,"position":[0,0,0],"renderOffset":[0,0,0]}
                        viewer.append(dict(id=p,entities=[inst],samples=[[64+i%32,95-i//32,rgba.tolist()] for i,rgba in enumerate(expected)]))
    assert sum(counts.values())==37 and len(counts)==7,counts
    (out/"viewer.json").write_text(json.dumps(viewer),encoding="utf8")
    print(dict(counts),visible,"painted source samples per export; raised placements",raised,flush=True)


if __name__=="__main__":
    check()
