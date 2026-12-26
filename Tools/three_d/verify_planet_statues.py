"""Replay the sandstone rotations and pinned gray statue drawings on their four source grids."""
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image, ImageColor

import author_planet_statues as statues
import author_planet_statue_pedestal as pedestal
from author_planet_terrain_flora import GLB_STAGE
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
from planet_statue_shapes import PROFILE
import scene
from sprite_states import vector2


def main():
    out = Path(gettempdir()) / "cmu-statue-review"
    art = out / "art"
    art.mkdir(parents=True, exist_ok=True)
    shutil.copy(statues.ART, art)
    shutil.copy(pedestal.ART, art)
    bm.surfaces.SOURCE = art
    models = bm.load_models(statues.MODELS)
    base, = bm.load_models(pedestal.MODELS)
    library = [*models, base]
    by_id = {m["id"]:m for m in models}
    refs = {m["referencePrototype"] for m in models}
    inv = json.loads((bm.ROOT / "Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"])
    defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs | {pedestal.PROTO}}
    fixture = out / "catalog.json"
    fixture.write_text(json.dumps(dict(models=library, parents={}, staticModels=True, spritePoses=library, statueSeats=True)))
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),
                    str(fixture)], check=True)
    yy, xx = np.mgrid[:32,:32]
    xy = np.column_stack(((xx.ravel()-15.5)/32, (31.5-yy.ravel())/32))
    for model in models:
        glb = GLB_STAGE / (model["id"]+".glb")
        assert glb.read_bytes() == bm.glb_bytes(model)
        roots, trace = placed_meshes(glb, standalone=True)
        sheet = Image.open(bm.resource_file(statues.RSI)/(model["referenceState"]+".png")).convert("RGBA")
        for side in (False, True):
            d = PROFILE[model["referenceDirection"]] if side else model["referenceDirection"]
            l,t = d%2*32,d//2*32
            source = np.asarray(sheet.crop((l,t,l+32,t+32))).reshape(-1,4)
            mask = source[:,3] > 0
            z,rgba = trace(roots[None],xy,front=not side,side=side)
            assert np.array_equal(np.isfinite(z),mask) and np.array_equal(rgba[mask],source[mask]), (model["id"],side)
    counts = Counter()
    bases, seated = Counter(), Counter()
    original = Image.open(bm.resource_file(statues.RSI)/(base["referenceState"]+".png")).convert("RGBA")
    color = ImageColor.getcolor(base["referenceTint"],"RGBA")
    painted = ((np.asarray(original,dtype=np.uint32)*color + 127)//255).astype(np.uint8).reshape(-1,4)
    base_mask = painted[:,3] != 0
    base_xy = np.column_stack(((xx.ravel()-15.5)/32, (yy.ravel()-15.5)/32))
    for path in (statues.RESOURCES / "Maps").rglob("*.yml"):
        if not re.search(statues.PATTERN, path.read_bytes()):
            continue
        header, records = scene.read_map(path, inv.get("mapPrototypeMigrations"))
        targets = {u:r for u,r in records.items() if r["prototype"] in refs}
        pedestals = {u:r for u,r in records.items() if r["prototype"] == pedestal.PROTO}
        assert targets.keys().isdisjoint(scene.hidden_container_entities(records))
        selected = {u:r for u,r in records.items() if u in targets or u in pedestals or {"Map", "MapGrid"}.intersection(r["components"])}
        region = scene.build_scene(header, selected, inv, library, defaults)
        region["map"]["path"] = str(path)
        region["tiles"] = []
        region["instances"] = [e for e in region["instances"] if e["id"] in targets or e["id"] in pedestals]
        world = scene.WorldTransforms(records, defaults)
        for whole in (False, True):
            raw, _ = export_region(region, library, [0,0,0], 10000, False, False, whole_scene=whole)
            output = out / f"{path.stem}-{whole}.glb"
            output.write_bytes(raw)
            roots, trace = placed_meshes(output)
            assert roots.keys() == targets.keys() | pedestals.keys()
            for uid, root in roots.items():
                if uid in pedestals:
                    z, rgba = trace(root,base_xy,oblique=True)
                    assert np.array_equal(np.isfinite(z),base_mask) and np.array_equal(rgba[base_mask],painted[base_mask])
                    x,y,_,_ = world.resolve(uid)
                    assert np.allclose(root["translation"],[x,0,-y-.125])
                    bases[path.stem] += int(whole)
                    continue
                prototype = targets[uid]["prototype"]
                x, y, yaw, _ = world.resolve(uid)
                sprite = {**defaults[prototype]["Sprite"], **targets[uid]["components"].get("Sprite", {})}
                direction = (statues.DIRECTIONS.index(sprite["overrideDir"]) if sprite.get("enableOverrideDir")
                             else (0,2,1,3)[round(yaw/(np.pi/2)) % 4])
                model = by_id[root["extras"]["modelId"]]
                assert model["referenceDirection"] == direction and model["referencePrototype"] == prototype
                ox, oy = vector2(sprite.get("offset","0,0"))
                paired = [k for k in pedestals if world.resolve(k)[:2] == (x,y)]
                if paired:
                    assert len(paired) == 1
                    px,z,pz = root["translation"]
                    assert np.isclose(z,15/32+.002)
                    # Independently project all stone voxels touching the floor
                    # onto the cap and check the exported top under their corners.
                    corners = []
                    for part in model["parts"]:
                        if part["label"] != "Carved stone" or part["min"][2] != 0:
                            continue
                        for u in (part["min"][0]+1e-5,part["max"][0]-1e-5):
                            for v in (part["min"][1]+1e-5,part["max"][1]-1e-5):
                                corners.append([px+u, pz-v])
                    cap = roots[paired[0]]
                    heights,_ = trace(cap,np.array(corners)-np.asarray(cap["translation"])[[0,2]])
                    assert corners and np.allclose(heights+.002,z), (path.stem,uid,heights)
                    seated[path.stem] += int(whole)
                else:
                    gx, gy = model.get("groundOffset", [0,0])
                    assert np.allclose(np.asarray(root["translation"])[[0,2]], [x+gx,-y-gy], rtol=0, atol=1e-5)
                    if model.get("sourcePinnedFacing"):
                        assert np.allclose(model["sourceSpriteOffset"], [ox,oy])
                        bounds = list(map(float, defaults[prototype]["Fixtures"]["fixtures"]["fix1"]["shape"]["bounds"].split(",")))
                        assert all(bounds[i] <= p["min"][i]+v <= p["max"][i]+v <= bounds[i+2]
                                   for p in model["parts"] for i,v in enumerate((gx,gy)))
                image = Image.open(bm.resource_file(statues.RSI)/(model["referenceState"]+".png")).convert("RGBA")
                l, t = direction%2*32, direction//2*32
                expected = np.asarray(image.crop((l,t,l+32,t+32))).reshape(-1,4)
                mask = expected[:,3] > 0
                z, rgba = trace(root, xy, front=True)
                assert np.array_equal(mask,np.isfinite(z)) and np.array_equal(expected[mask],rgba[mask]), (
                    path.stem,uid,model["id"],root["extras"]["renderYaw"],np.sum(np.any(expected[mask]!=rgba[mask],axis=1)))
                if whole:
                    counts[path.stem] += 1
    assert counts == {"LV624MultiZ0":4, "huntership":14, "huntership_lower":9, "huntership_upper":7}, counts
    assert bases == {"huntership_lower":9, "huntership_upper":6} and sum(seated.values()) == 16
    print(dict(bases),"pedestals;",dict(seated),"seated statues")
    print(dict(counts), "saved transforms, direction selections and source pixels matched in both exports")


if __name__ == "__main__":
    main()
