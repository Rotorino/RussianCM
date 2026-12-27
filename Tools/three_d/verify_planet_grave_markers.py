"""Replay the grave marker profiles and the offset cross beside Bosenmori's stone."""
from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_grave_markers as markers
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def main():
    out=Path(gettempdir())/"cmu-grave-marker-review"
    out.mkdir(exist_ok=True)
    models=bm.load_models(markers.MODELS)
    by={m["referencePrototype"]:m for m in models}
    yy,xx=np.mgrid[:32,:32]
    xy=np.stack(((xx.ravel()-15.5)/32,(31.5-yy.ravel())/32),axis=1)
    sources={}
    for p,m in by.items():
        rgba=np.array(Image.open(bm.resource_file(m["referenceRsi"])/(m["referenceState"]+".png")).convert("RGBA"))
        sources[p]=rgba.reshape(-1,4)
        file=GLB_STAGE/(m["id"]+".glb")
        assert file.read_bytes()==bm.glb_bytes(m)
        roots,trace=placed_meshes(file,standalone=True)
        height,color=trace(roots[None],xy,front=True)
        mask=sources[p][:,3]>0
        assert np.array_equal(np.isfinite(height),mask) and np.array_equal(color[mask],sources[p][mask]),p
    fixture=out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=models,parents={},staticModels=True)),encoding="utf8")
    checker=Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"
    subprocess.run(["pwsh","-NoProfile","-File",str(checker),str(fixture)],check=True)
    fixture=out/"live-offset.json"
    fixture.write_text(json.dumps(dict(models=models,parents={},trees=[],fog=[],sourceCases=[],
                                       graveCrossOffset=by["RMCGraveCross"])),encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(checker),str(fixture)],check=True)
    inv=json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults={p:inventory.component_map(resolver.resolve(p)) for p in by}
    counts=Counter()
    for path in (RESOURCES/"Maps").rglob("*.yml"):
        if b"- proto: RMCGrave" not in path.read_bytes():
            continue
        header,records=scene.read_map(path,inv.get("mapPrototypeMigrations"))
        targets={uid:r for uid,r in records.items() if r["prototype"] in by}
        if not targets:
            continue
        grids={uid:r for uid,r in records.items() if {"MapGrid","Map"}.intersection(r["components"])}
        world=scene.WorldTransforms(records,defaults)
        region=scene.build_scene(header,{**grids,**targets},inv,models,defaults)
        region["map"]["path"]=str(path)
        region["tiles"]=[]
        region["instances"]=[row for row in region["instances"] if row["id"] in targets]
        assert all(row["modelId"]==by[row["prototype"]]["id"] and row["matchKind"]=="exact" for row in region["instances"]),region["instances"]
        if 39638 in targets:
            pair=[row for row in region["instances"] if row["id"] in (39625,39638)]
            (out/"bosenmori-pair.json").write_text(json.dumps(dict(instances=pair,variants=region["geometryVariants"])),encoding="utf8")
        for whole in (False,True):
            file=out/f"{path.stem}-{whole}.glb"
            raw,_=export_region(region,models,[0,0,0],10000,False,False,whole_scene=whole)
            file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            assert roots.keys()==targets.keys()
            for uid,record in targets.items():
                p=record["prototype"]
                x,y,yaw,_=world.resolve(uid)
                ox,oy=scene.finite_vector(record["components"].get("Sprite",{}).get("offset","0,0"))
                assert yaw==0 and np.allclose(roots[uid]["translation"],[x+ox,0,-y-oy]),(uid,roots[uid])
                height,color=trace(roots[uid],xy,front=True)
                mask=sources[p][:,3]>0
                assert np.array_equal(np.isfinite(height),mask) and np.array_equal(color[mask],sources[p][mask])
                if whole:
                    counts[p]+=1
            if 39638 in targets:
                stone,cross=roots[39625],roots[39638]
                offset=np.array(cross["translation"])-stone["translation"]
                assert np.allclose(offset,[-.3125,0,.125])
                a,_=trace(stone,xy,front=True)
                b,paint=trace(cross,xy-offset[[0,1]],front=True)
                overlap=np.isfinite(a)&np.isfinite(b)
                assert overlap.any() and np.all(b[overlap]+offset[2]>a[overlap])
                # The front view translates the cross ten source pixels left.
                reference=np.roll(sources["RMCGraveCross"].reshape(32,32,4),-10,axis=1)
                assert np.array_equal(paint[overlap],reference.reshape(-1,4)[overlap])
                print(path.stem,whole,int(overlap.sum()),"foreground cross samples",flush=True)
    assert counts=={"RMCGraveCross":3,"RMCGravestone1":13}
    print(dict(counts),"saved identities checked")


if __name__=="__main__":
    main()
