"""Check exact native bindings, source-facing geometry, and placed exports for N14 mining scenery."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_mine_scenery as mine
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def source_picture(state):
    return np.array(Image.open(mine.SOURCE/(state+".png")).convert("RGBA"))


def source_samples(state):
    source=source_picture(state)
    bottom=int(np.where(source[:,:,3])[0].max()+1)
    yy,xx=np.mgrid[:32,:32]
    return source,np.stack(((xx.ravel()+.5-16)/32,(bottom-yy.ravel()-.5)/32),axis=1)


def check(root,trace,state):
    source,xy=source_samples(state)
    h,pixels=trace(root,xy,front=True)
    painted=source[:,:,3].ravel()>0
    assert np.array_equal(np.isfinite(h),painted),state
    assert np.array_equal(pixels[painted],source.reshape(-1,4)[painted]),state
    # Verify that the back faces carry volume, including the post behind the
    # arrow and separate near/far faces of the fallen cart.
    assert len(np.unique(h[painted].round(3))) >= (5 if state=="minecart_fallen" else 2)
    return int(painted.sum())


def main():
    output=Path(gettempdir())/"cmu-discarded-scenery-review"
    output.mkdir(exist_ok=True)
    models=bm.load_models(mine.MODELS)
    by={p:m for m in models for p in m["sourcePrototypes"]}
    fixture=output/"mine-catalog.json"
    fixture.write_text(json.dumps(dict(models=models,parents={},staticModels=True)),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    colored=0
    for m in models:
        roots,trace=placed_meshes(GLB_STAGE/(m["id"]+".glb"),standalone=True)
        colored+=check(roots[None],trace,m["referenceState"])
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={p:inventory.component_map(resolver.resolve(p)) for p in by}
    assert defaults["DecorMinecart"]["Sprite"]==defaults["SalvageSpawnerMinecart"]["Sprite"]
    for p,m in by.items():
        sprite=defaults[p]["Sprite"]
        assert sprite["state"]==m["referenceState"] and sprite["sprite"]==mine.RSI and sprite["noRot"]
    count=0
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        if not set(re.findall(rb"(?m)^- proto: (DecorMinecart|SalvageSpawnerMinecart|DecorSignLeftMine|DecorSignRightMine)\r?$",path.read_bytes())):
            continue
        header,recs=scene.read_map(path)
        targets={uid for uid,r in recs.items() if r["prototype"] in by}
        selection={uid:r for uid,r in recs.items() if uid in targets or {"Map","MapGrid"}.intersection(r["components"])}
        world=scene.WorldTransforms(recs,defaults)
        placed=scene.build_scene(header,selection,inv,models,defaults)
        placed["map"]["path"]=str(path)
        placed["tiles"]=[]
        placed["instances"]=[e for e in placed["instances"] if e["id"] in targets]
        assert targets=={e["id"] for e in placed["instances"]}
        for whole in (False,True):
            raw,_=export_region(placed,models,[0,0,0],10000,False,False,whole_scene=whole)
            file=output/(path.stem+("-mine-whole.glb" if whole else "-mine-region.glb"))
            file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            assert roots.keys()==targets
            for e in placed["instances"]:
                uid=e["id"]
                m=by[e["prototype"]]
                x,y,_,_=world.resolve(uid)
                assert e["modelId"]==m["id"] and e["matchKind"]=="exact"
                assert np.allclose(roots[uid]["translation"],[x,0,-y]) and np.allclose(roots[uid]["rotation"],[0,0,0,1])
                check(roots[uid],trace,m["referenceState"])
        count+=len(targets)
        print(path.stem,len(targets),"saved identities in both exports",flush=True)
    assert count==19
    print(colored,"painted source texels;",count,"placed instances")


if __name__=="__main__":
    main()
