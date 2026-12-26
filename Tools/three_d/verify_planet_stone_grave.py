"""Compare both storage poses with the stock layer composite in the source projection."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_stone_grave as grave
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def check(wooden=False):
    out = Path(gettempdir()) / "cmu-stone-grave-review"
    art = out/"art"
    art.mkdir(parents=True, exist_ok=True)
    shutil.copy(grave.ART, art)
    if wooden:
        shutil.copy(grave.WOOD_ART, art)
    bm.surfaces.SOURCE = art
    grave.main(check=True, wooden=wooden)
    models = bm.load_models(grave.WOOD_MODELS if wooden else grave.MODELS)
    inv = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    proto = "CrateWoodenGrave" if wooden else "CrateStoneGrave"
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]["entity"])
    defaults = {proto:inventory.component_map(resolver.resolve(proto))}
    src = bm.resource_file(grave.WOOD_RSI if wooden else grave.RSI)
    base = Image.open(src/"base.png").convert("RGBA")
    expected = {s:np.asarray(Image.alpha_composite(base,Image.open(src/(s+".png")).convert("RGBA"))).reshape(-1,4)
                for s in ("open","closed")}
    yy, xx = np.mgrid[:32,:32]
    xy = np.column_stack(((xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32))
    counts = Counter()
    viewer = {}
    for path in (grave.RESOURCES/"Maps").rglob("*.yml"):
        if (f"\n- proto: {proto}\n").encode() not in path.read_bytes().replace(b"\r\n",b"\n"):
            continue
        header, records = scene.read_map(path, inv.get("mapPrototypeMigrations"))
        targets = {u:r for u,r in records.items() if r["prototype"]==proto}
        assert all(r["components"].keys()=={"Transform"} for r in targets.values())
        grids = {u:r for u,r in records.items() if {"Map","MapGrid"}.intersection(r["components"])}
        for state in ("closed","open","labelled"):
            placed = deepcopy(targets)
            for r in placed.values():
                if state=="open":
                    r["components"]["EntityStorage"] = {"open":True}
                if state=="labelled":
                    r["components"]["ContainerContainer"] = {"containers":{"paper_label":{"ent":12345}}}
            region = scene.build_scene(header, {**grids,**placed}, inv, models, defaults)
            region["map"]["path"] = str(path)
            region["tiles"] = []
            region["instances"] = [e for e in region["instances"] if e["id"] in placed]
            assert {e["id"] for e in region["instances"]} == targets.keys()
            if state=="labelled":
                assert all(e["modelId"] is None for e in region["instances"])
                continue
            assert all(e["matchKind"]=="exact" and e["spriteState"]==state for e in region["instances"]), region["instances"]
            for whole in (False,True):
                file = out/f"{path.stem}-{proto}-{state}-{whole}.glb"
                raw,_ = export_region(region, models, [0,0,0], 10000, False, False, whole_scene=whole)
                file.write_bytes(raw)
                roots,trace = placed_meshes(file)
                assert roots.keys()==targets.keys()
                for uid,root in roots.items():
                    height,rgba = trace(root,xy,oblique=True)
                    mask = expected[state][:,3]>0
                    assert np.array_equal(np.isfinite(height),mask) and np.array_equal(rgba[mask],expected[state][mask]), (
                        path.stem, uid, state, whole, np.flatnonzero(np.any(rgba!=expected[state],axis=1)).tolist())
                    if state not in viewer:
                        offset_height,_ = trace(root,xy+[0,.1/32],oblique=True)
                        entity = next(e for e in region["instances"] if e["id"]==uid)
                        viewer[state] = dict(id=proto+state, oblique=True, entities=[{**entity,"position":[0,0,0]}],
                            variants=region["geometryVariants"], samples=[
                                [64+i%32,95-i//32,paint.tolist(),bool(mask[i] and offset_height[i]<height[i])]
                                for i,paint in enumerate(expected[state])])
            counts[state] += len(placed)
    assert counts==dict.fromkeys(("closed","open"),6 if wooden else 8)
    print(proto, dict(counts), "saved closed and simulated open graves;", {s:int((v[:,3]>0).sum()) for s,v in expected.items()}, "matching source pixels per pose")
    return list(viewer.values()), models


if __name__=="__main__":
    stone, stone_models = check()
    wood, wood_models = check(wooden=True)
    out = Path(gettempdir())/"cmu-stone-grave-review"
    (out/"viewer.json").write_text(json.dumps(stone+wood))
    fixture = out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=stone_models+wood_models, parents={}, graves=True)))
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
