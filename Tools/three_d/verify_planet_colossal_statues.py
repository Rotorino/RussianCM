"""Replay the six Hunter Ship warriors, their pedestal contacts and source shadows."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image, ImageColor

import author_planet_statue_pedestal as pedestal
import author_planet_colossal_warriors as warriors
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def viewer_cases(figures):
    sheet = Image.open(bm.resource_file(warriors.RSI)/"ancient_statue.png").convert("RGBA")
    base, = bm.load_models(pedestal.GIANT_MODELS)
    cap = np.asarray(Image.open(bm.resource_file(base["referenceRsi"])/(base["referenceState"]+".png")).convert("RGBA"),dtype=np.uint32)
    tint = ImageColor.getcolor(base["referenceTint"],"RGBA")
    cap = Image.fromarray(((cap*tint+127)//255).astype(np.uint8))
    for model in figures:
        top = 112 if model["referenceDirection"]==2 else 0
        frame = sheet.crop((0,top,80,top+112))
        front = np.zeros((112,80),bool)
        for part in model["parts"]:
            if part["label"] != "Carved face":
                continue
            l = round(40+32*part["min"][0])
            t = round(112-32*(part["min"][1]+part["max"][2]))
            skin = np.asarray(bm.surfaces.load_surfaces()[part["surface"]]["image"])[:,:,3]
            h,w = skin.shape
            front[t:t+h,l:l+w] |= skin>0
        samples = [[40+x,135-y,frame.getpixel((x,y)),bool(front[y,x])] for y in range(112) for x in range(80)]
        yield dict(id=model["id"],oblique=True,entities=[dict(id=1,modelId=model["id"],position=[0,0,-1.75])],
                   samples=samples)
        # Independently apply stock's centered RSI bounds and saved offsets.
        # Check the blended viewer and the native alpha-tested preview against
        # the same opaque result for every translucent shadow texel.
        ox,oy = model["sourceSpriteOffset"]
        dx = round(32*(ox-.5))-8
        dy = -round(32*(oy-.5))-24
        composite = cap.copy()
        composite.alpha_composite(frame,(dx,dy))
        shade = np.asarray(frame)[:,:,3]
        ys,xs = np.where((shade>0)&(shade<255))
        native = bm.surfaces.load_surfaces()[model["id"]+"SeatedShadow"]["image"]
        l,t = xs.min(),ys.min()
        samples = []
        for y,x in zip(ys,xs):
            color = composite.getpixel((x+dx,y+dy))
            assert native.getpixel((x-l,y-t)) == color
            samples.append([40+int(x),135-int(y),color])
        assert len(samples) == 227
        base_pos = [.5-ox,.5-oy+1.75+.4375,-1.75-.4395]
        yield dict(id=model["id"]+" seated shadow",oblique=True,entities=[
            dict(id=1,modelId=model["id"],position=[0,0,-1.75]),
            dict(id=2,modelId=base["id"],position=base_pos)],samples=samples)


def main(neighbors=None):
    out = Path(gettempdir()) / "cmu-colossal-statue-review"
    art = out / "art"
    art.mkdir(parents=True, exist_ok=True)
    shutil.copy(pedestal.GIANT_ART, art)
    shutil.copy(warriors.ART, art)
    bm.surfaces.SOURCE = art
    base, = bm.load_models(pedestal.GIANT_MODELS)
    figures = bm.load_models(warriors.MODELS)
    library = [base,*figures]
    index = json.loads((bm.ROOT/"Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    definitions = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"])
    defaults = {m["referencePrototype"]:inventory.component_map(definitions.resolve(m["referencePrototype"])) for m in library}
    sprite = defaults[pedestal.GIANT_PROTO]["Sprite"]
    layer, = sprite["layers"]
    pixels = np.asarray(Image.open(bm.resource_file(sprite["sprite"])/(layer["state"]+".png")).convert("RGBA"),
                        dtype=np.uint32)
    expected = ((pixels * ImageColor.getcolor(layer["color"], "RGBA") + 127)//255).astype(np.uint8).reshape(-1,4)
    mask = expected[:,3] > 0
    assert mask.sum() == 4094
    yy,xx = np.mgrid[:64,:64]
    xy = np.column_stack(((xx.ravel()-31.5)/32, (yy.ravel()-31.5)/32))
    fixture = out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=library,parents={},staticModels=True,spritePoses=library,
                                       colossalBase=pedestal.GIANT_PROTO)))
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),
                    str(fixture)],check=True)
    total = 0
    sy,sx = np.mgrid[:112,:80]
    figure_xy = np.column_stack(((sx.ravel()-39.5)/32,(sy.ravel()-111.5)/32))
    sheet = np.asarray(Image.open(bm.resource_file(warriors.RSI)/"ancient_statue.png").convert("RGBA"))
    model_ids = {m["referencePrototype"]:m["id"] for m in figures}
    if neighbors:
        existing,trace_existing = placed_meshes(neighbors)
    pairs,occluded = 0,{}
    for path in (pedestal.RESOURCES/"Maps").rglob("*.yml"):
        if not re.search(rb"(?m)^- proto: "+pedestal.GIANT_PROTO.encode()+rb"\r?$",path.read_bytes()):
            continue
        header,records = scene.read_map(path,index.get("mapPrototypeMigrations"))
        bases = {u for u,r in records.items() if r["prototype"] == pedestal.GIANT_PROTO}
        statues = {u for u,r in records.items() if r["prototype"] in model_ids}
        world = scene.WorldTransforms(records)
        assert (bases|statues).isdisjoint(scene.hidden_container_entities(records))
        assert sorted(world.resolve(u) for u in bases) == sorted(world.resolve(u) for u in statues)
        local = {u:r for u,r in records.items() if u in bases|statues or {"Map","MapGrid"}.intersection(r["components"])}
        region = scene.build_scene(header,local,index,library,defaults)
        region["map"]["path"] = str(path)
        region["tiles"] = []
        for whole in (False,True):
            raw,_ = export_region(region,library,[0,0,0],10000,False,False,whole_scene=whole)
            output = out/f"{path.stem}-{whole}.glb"
            output.write_bytes(raw)
            roots,trace = placed_meshes(output)
            assert roots.keys() == bases|statues
            for uid,root in roots.items():
                x,y,_,_ = world.resolve(uid)
                if uid in statues:
                    proto = records[uid]["prototype"]
                    model = next(m for m in figures if m["id"]==model_ids[proto])
                    assert root["extras"]["modelId"]==model["id"] and root["extras"]["matchKind"]=="exact"
                    offset = [float(i) for i in defaults[proto]["Sprite"]["offset"].split(",")]
                    assert np.allclose(root["translation"],[x+offset[0],.4395,-y-offset[1]+1.75+.4375]), root
                    top = 112 if model["referenceDirection"]==2 else 0
                    source = sheet[top:top+112,:80].reshape(-1,4)
                    height,rgba = trace(root,figure_xy,oblique=True)
                    assert np.array_equal(rgba,source) and np.array_equal(np.isfinite(height),source[:,3]!=0)
                    if whole and neighbors:
                        solid = source[:,3]==255
                        statue_position = np.array(root["translation"])+[0,-3,0]
                        hidden = np.zeros(solid.sum(),bool)
                        for other,node in existing.items():
                            extras = node["extras"]
                            if other in bases|statues or extras["sourcePosition"][2]!=-3:
                                continue
                            delta = statue_position-node["translation"]
                            if max(abs(delta[[0,2]]))>3:
                                continue
                            p,_ = trace_existing(node,figure_xy[solid]+[delta[0],delta[2]-delta[1]],oblique=True)
                            covered = p>=height[solid]+delta[2]+delta[1]-1e-5
                            pairs += 1
                            if covered.any():
                                assert extras["sourcePrototype"]=="CMUHunterShipWallTurfClosedWallHuntershipInnerhullHunterBase"
                                assert np.isclose(y-extras["sourcePosition"][1],3)
                                hidden |= covered
                        occluded[uid] = int(hidden.sum())
                    foot = np.array([[(p["min"][0]+p["max"][0])/2,-(p["min"][1]+p["max"][1])/2]
                                     for p in model["parts"] if p["label"]=="Carved stone"])
                    support, = [roots[k] for k in bases if world.resolve(k)[:2]==(x,y)]
                    delta = np.array(root["translation"])-support["translation"]
                    under,_ = trace(support,foot+delta[[0,2]])
                    assert len(foot)>1 and np.allclose(under,delta[1]-.002)
                    continue
                assert root["extras"]["matchKind"] == "exact" and root["extras"]["modelId"] == base["id"]
                assert np.allclose(root["translation"],[x+.5,0,-y-.5])
                height,rgba = trace(root,xy,oblique=True)
                assert np.array_equal(np.isfinite(height),mask) and np.array_equal(rgba[mask],expected[mask]), uid
        total += len(bases)
    assert total == 6
    print(f"{total} seated warriors and bases matched all source RGBA samples in both placed exports.")
    if neighbors:
        print(f"{pairs} neighboring meshes in {neighbors.name}; foreground wall occlusions by saved UID: {occluded}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--neighbors",type=Path)
    main(parser.parse_args().neighbors)
