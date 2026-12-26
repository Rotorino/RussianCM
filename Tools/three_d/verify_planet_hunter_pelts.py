"""Verify saved pelt identities, directional tint and 64-pixel footprint in both placed exports."""
from collections import Counter
import json
from pathlib import Path
import struct
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import ImageColor

import author_planet_hunter_pelts as pelts
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene
from verify_planet_hunter_glows import source, sprites


def check():
    out = Path(gettempdir()) / "cmu-hunter-pelt-review"
    out.mkdir(exist_ok=True)
    models = bm.load_models(pelts.MODELS)
    by = {m["referencePrototype"]:m for m in models}
    defaults = {uid:inventory.component_map(sprites().resolve(uid)) for uid in by}
    originals = {}
    yy, xx = np.mgrid[:64, :64]
    for uid, model in by.items():
        pixels, ox, oy, depth = source(uid)
        assert depth == "FloorObjects"
        layer, = defaults[uid]["Sprite"]["layers"]
        tint = ImageColor.getcolor(layer.get("color", "#FFFFFF"), "RGBA")
        pixels=np.rint(pixels.astype(float)*tint/255).astype(np.uint8)
        xy = np.column_stack(((xx.ravel()-31.5)/32, (yy.ravel()-31.5)/32))
        originals[uid] = pixels.reshape(-1,4), xy, ox, oy
        raw = bm.glb_bytes(model)
        assert (GLB_STAGE/(model["id"]+".glb")).read_bytes() == raw
        size, = struct.unpack_from("<I",raw,12)
        doc = json.loads(raw[20:20+size])
        for m in doc["materials"]:
            factor = m["pbrMetallicRoughness"]["baseColorFactor"]
            assert np.allclose(factor, [1,1,1,1])
    fixture = out / "catalog.json"
    fixture.write_text(json.dumps(dict(models=models, parents={}, staticModels=True,pinnedPelts=True)), encoding="utf8")
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    inv = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    counts = Counter()
    visible = 0
    overlaps = []
    viewer = []
    decks=[]
    for family in ("hunter_deck","hunter_lights"):
        decks.extend(bm.load_models(bm.WORLD_SOURCE/f"colony_architecture_{family}.yml"))
    deck_refs={ref for m in decks for ref in m["sourcePrototypes"]}
    defaults.update({ref:inventory.component_map(sprites().resolve(ref)) for ref in deck_refs})
    deck_contacts=Counter()
    depths={"FloorTiles":-14,"FloorObjects":-13,"HighFloorObjects":-5,"SmallObjects":1,"OverMobs":7}
    for path in sorted((RESOURCES/"Maps").rglob("*.yml")):
        if b"PlacedObjStructurePropIceColonyTigerRug" not in path.read_bytes():
            continue
        header, records = scene.read_map(path,inv.get("mapPrototypeMigrations"))
        targets = {uid:r for uid,r in records.items() if r["prototype"] in by}
        selected = {uid:r for uid,r in records.items() if uid in targets or {"Map","MapGrid"}.intersection(r["components"])}
        world = scene.WorldTransforms(records,defaults)
        centers=[world.resolve(uid) for uid in targets]
        for uid,r in records.items():
            if r["prototype"] in deck_refs:
                x,y,_,grid=world.resolve(uid)
                if any(grid==g and max(abs(x-px),abs(y-py))<=3.5 for px,py,_,g in centers):
                    selected[uid]=r
        region = scene.build_scene(header,selected,inv,models+decks,defaults)
        region["map"]["path"] = str(path)
        region["tiles"] = []
        region["instances"] = [e for e in region["instances"] if e["id"] in targets or e["prototype"] in deck_refs]
        poses=[]
        for e in region["instances"]:
            if e["id"] not in targets:
                continue
            paint,_,ox,oy = originals[e["prototype"]]
            x,y,_,_=world.resolve(e["id"])
            poses.append((-(y+oy),e["id"],x+ox,y+oy,e,paint.reshape(64,64,4)))
        for _,uid,cx,cy,_,_ in poses:
            canvas=np.zeros((64,64,4),dtype=np.uint8)
            group=[]
            for _,_,px,py,e,paint in sorted(poses):
                dx,dy=round((px-cx)*32),round((cy-py)*32)
                if max(abs(dx),abs(dy))>=64:
                    continue
                inst={**e,"position":[e["position"][0]-cx,e["position"][1]-cy,0]}
                group.append(inst)
                crop=paint[max(0,-dy):min(64,64-dy),max(0,-dx):min(64,64-dx)]
                view=canvas[max(0,dy):min(64,64+dy),max(0,dx):min(64,64+dx)]
                view[crop[:,:,3]>0]=crop[crop[:,:,3]>0]
            viewer.append(dict(id=f"{path.stem} pelt {uid}",entities=group,
                               samples=[[48+x,111-y,canvas[y,x].tolist()] for y in range(64) for x in range(64)]))
        for whole in (False,True):
            data,_ = export_region(region,models+decks,[0,0,0],10000,False,False,whole_scene=whole)
            file = out/f"{path.stem}-{whole}.glb"
            file.write_bytes(data)
            roots, trace = placed_meshes(file)
            assert targets.keys() <= roots.keys(), (path, set(targets)-roots.keys())
            nearby=[e for e in region["instances"] if e["prototype"] in deck_refs]
            for e in region["instances"]:
                uid, proto = e["id"], e["prototype"]
                if uid not in targets:
                    continue
                x,y,_,_ = world.resolve(uid)
                assert e["matchKind"]=="exact" and e["modelId"]==by[proto]["id"]
                root = roots[uid]
                expected, xy, ox, oy = originals[proto]
                assert np.allclose(root["translation"],[x+ox,0,-y-oy]), (uid,root["translation"])
                z, rgba = trace(root,xy)
                mask = expected[:,3]>0
                assert np.array_equal(np.isfinite(z),mask) and np.array_equal(rgba[mask],expected[mask]), (uid,proto)
                for other in nearby:
                    did=other["id"]
                    assert did in roots,(did,other.get("unsupportedState"))
                    delta=np.array(root["translation"])-roots[did]["translation"]
                    if np.max(np.abs(delta[[0,2]]))>=1.5:
                        continue
                    q=xy+delta[[0,2]]
                    inside=(np.abs(q)<.5).all(axis=1)&mask
                    if not inside.any():
                        continue
                    dz,deck_rgba=trace(roots[did],q[inside])
                    painted=(deck_rgba[:,3]>0)&np.any(deck_rgba!=expected[inside],axis=1)
                    if not painted.any():
                        continue
                    ds=defaults[other["prototype"]]["Sprite"]
                    # Clyde sorts by the screen bounding box, 64 pixels for the pelt and 32 for the deck.
                    center_y=-roots[did]["translation"][2]
                    later=(-13,0,-y-oy+1,uid)>(depths[ds["drawdepth"]],ds.get("renderOrder",0),-center_y+.5,did)
                    difference=z[inside][painted]-(dz[painted]-delta[1])
                    assert ((difference>0) if later else (difference<0)).all(),(uid,did,int(painted.sum()),difference.min(),difference.max())
                    deck_contacts[whole]+=int(painted.sum())
                    partial=(deck_rgba[:,3]>0)&(deck_rgba[:,3]<128)
                    if whole and partial.any():
                        samples=[]
                        for i,cover in zip(np.flatnonzero(inside)[partial],deck_rgba[partial]):
                            alpha=cover[3]/255 if not later else 0
                            rgb=np.rint(cover[:3]*alpha+expected[i,:3]*(1-alpha)).astype(int)
                            samples.append([48+int(i%64),111-int(i//64),[*rgb.tolist(),255]])
                        group=[{**item,"position":[item["position"][0]-x-ox,item["position"][1]-y-oy,0]} for item in (e,other)]
                        viewer.append(dict(id=f"Hunter translucent deck {did} and pelt {uid}",entities=group,samples=samples))
                if not whole:
                    continue
                counts[proto] += 1
                visible += int(mask.sum())
                for other in targets:
                    if other >= uid:
                        continue
                    px,py,_,_ = world.resolve(other)
                    if abs(px-x)>4 or abs(py-y)>4:
                        continue
                    delta = np.array(root["translation"]) - roots[other]["translation"]
                    other_z,_ = trace(roots[other], xy + delta[[0,2]])
                    overlap = int((mask & np.isfinite(other_z)).sum())
                    if overlap:
                        _,_,_,other_oy = originals[targets[other]["prototype"]]
                        higher = (-y-oy,uid) > (-py-other_oy,other)
                        covered = mask & np.isfinite(other_z)
                        assert ((z[covered]>other_z[covered]) if higher else (z[covered]<other_z[covered])).all(), (uid,other)
                        overlaps.append((uid,other,overlap))
    assert sum(counts.values()) == 43 and len(counts) == 33
    (out/"viewer.json").write_text(json.dumps(viewer),encoding="utf8")
    print(sum(counts.values()), "placements,", visible, "painted pixels per export,",len(overlaps),
          "intersecting pelt pairs,",sum(o[2] for o in overlaps),"overlap samples; deck contacts by export",dict(deck_contacts))


if __name__ == "__main__":
    check()
