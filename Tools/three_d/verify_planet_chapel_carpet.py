"""Replay the fixed chapel, blue and pink carpet sections at all their saved rotations."""
from collections import Counter
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import build_models as bm
import inventory
import scene
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def main():
    models=bm.load_models(bm.WORLD_SOURCE/"planet_chapel_carpet.yml")
    models+=bm.load_models(bm.WORLD_SOURCE/"planet_patterned_carpets.yml")
    by={m["referencePrototype"]:m for m in models}
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={proto:inventory.component_map(resolver.resolve(proto)) for proto in by}
    images={}
    for proto,model in by.items():
        assert (GLB_STAGE/(model["id"]+".glb")).read_bytes()==bm.glb_bytes(model)
        sprite=defaults[proto]["Sprite"]
        assert "IconSmooth" not in defaults[proto] and not sprite.get("noRot",False)
        assert sprite["state"]==model["referenceState"] and sprite["drawdepth"]=="FloorTiles"
        source=bm.resource_file(sprite["sprite"])
        state,=[s for s in json.loads((source/"meta.json").read_bytes())["states"] if s["name"]==sprite["state"]]
        assert state.get("directions",1)==1 and "delays" not in state
        images[proto]=np.array(Image.open(source/(state["name"]+".png")).convert("RGBA"))
    yy,xx=np.mgrid[:32,:32]
    xy=np.stack(((xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32),axis=1)
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    proto="CarpetChapel"
    variants=[row for row in inv["maps"] if proto in row["prototypeCounts"]]
    assert sum(row["prototypeCounts"][proto] for row in variants)==190
    assert sum({row["path"]:row["prototypeCounts"][proto] for row in variants}.values())==158
    out=Path(gettempdir())/"cmu-chapel-carpet-review"
    out.mkdir(exist_ok=True)
    fixture=out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=models,parents={},staticModels=True,rotatingCarpets=list(by))),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    counts=Counter()
    sections=Counter()
    marker=re.compile(rb"(?m)^- proto: (CarpetChapel|RMCCarpet(?:Blue|Pink)[1-9])\r?$")
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        if not marker.search(path.read_bytes()):
            continue
        header,records=scene.read_map(path)
        uids={uid for uid,r in records.items() if r["prototype"] in by}
        selected={uid:r for uid,r in records.items() if uid in uids or {"MapGrid","Map"}.intersection(r["components"])}
        transforms=scene.WorldTransforms(records,defaults)
        placed=scene.build_scene(header,selected,inv,models,defaults)
        placed["map"]["path"]=str(path)
        placed["tiles"]=[]
        placed["instances"]=[e for e in placed["instances"] if e["id"] in uids]
        assert all(e["modelId"]==by[e["prototype"]]["id"] and e["matchKind"]=="exact" for e in placed["instances"])
        for whole in (False,True):
            raw,_=export_region(placed,models,[0,0,0],10000,False,False,whole_scene=whole)
            glb=out/f"{path.stem}-{whole}.glb"
            glb.write_bytes(raw)
            roots,trace=placed_meshes(glb)
            assert roots.keys()==uids
            for uid,root in roots.items():
                proto=records[uid]["prototype"]
                x,y,yaw,_=transforms.resolve(uid)
                assert np.allclose(root["translation"],[x,0,-y])
                c,s=math.cos(yaw),math.sin(yaw)
                height,paint=trace(root,xy @ np.array([[c,-s],[s,c]]))
                assert np.allclose(height,.014)
                assert np.array_equal(paint.reshape(32,32,4),images[proto]),(path,uid,yaw)
                if whole:
                    sections[proto]+=1
                    if proto=="CarpetChapel":
                        turn=round(yaw/(math.pi/2))
                        assert abs(yaw-turn*math.pi/2)<1e-6
                        counts[turn%4]+=1
        print(path.name,len(uids),flush=True)
    assert counts=={0:39,1:41,2:39,3:39},counts
    assert sections.keys()==by.keys()
    assert sum(sections.values())-sections["CarpetChapel"]==166
    print(dict(sections),"unique saved section counts")
    print(dict(counts),"saved orientations, all 1024 source texels in both placed exports")


if __name__=="__main__":
    main()
