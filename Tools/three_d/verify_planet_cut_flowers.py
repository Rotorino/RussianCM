"""Replay the saved cut flowers with nearby placed geometry in both export modes."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_cut_flowers as flowers
import build_models as bm
from export_scene import export_region
from cut_flower_placement import source_order
from vase_placement import LEANING_BLUE, MEMORIAL_EDGE, WREATH, MEDAL, EMERALD
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def viewer_contacts(library, inv, resolver):
    result = []
    for name, flower, neighbor, support in (("USSBushMultiZ1",666,6421,None), ("SolarisRidgeMultiZ0",24301,495,436)):
        path, = (flowers.RESOURCES / "Maps").rglob(name+".yml")
        header, records = scene.read_map(path, inv.get("mapPrototypeMigrations"))
        mounts = (27612, 4429) if flower == 24301 else ()
        selected = {uid:r for uid,r in records.items() if uid in (flower,neighbor,support,*mounts) or
                    {"Map", "MapGrid"}.intersection(r["components"])}
        defaults = {p:inventory.component_map(resolver.resolve(p)) for p in
                    {r["prototype"] for r in selected.values() if r["prototype"]}}
        region = scene.build_scene(header, selected, inv, library, defaults)
        entities = {e["id"]:e for e in region["instances"]}
        x, y, _ = entities[flower]["position"]
        displayed = [{**entities[u], "position":[entities[u]["position"][0]-x,entities[u]["position"][1]-y,0]}
                     for u in (flower,neighbor,*mounts)]
        sprite = defaults[entities[flower]["prototype"]]["Sprite"]
        frame = np.asarray(Image.open(bm.resource_file(sprite["sprite"])/"produce.png").convert("RGBA"))
        samples = [[64+int(c),95-int(r),frame[r,c].tolist()] for r,c in zip(*np.where(frame[:,:,3]))]
        result.append(dict(id=name+" flower", entities=displayed, variants=region["geometryVariants"], samples=samples))
    path, = (flowers.RESOURCES/"Maps").rglob("USSBushMultiZ1.yml")
    header, records = scene.read_map(path,inv.get("mapPrototypeMigrations"))
    for uid, peers in ((3602,(666,6421,6428,91)), (6422,(1603,3571)), (666,(3602,6421,6428,91)),
                       (1740,(6427,1603,3571,6422,3601)), (6427,(1740,1603,3571,6422,3601))):
        selected = {u:r for u,r in records.items() if u in (uid,*peers) or {"Map","MapGrid"}.intersection(r["components"])}
        defaults = {p:inventory.component_map(resolver.resolve(p)) for p in
                    {r["prototype"] for r in selected.values() if r["prototype"]}}
        region = scene.build_scene(header,selected,inv,library,defaults)
        entities = {e["id"]:e for e in region["instances"]}
        origin = np.array(entities[uid]["position"])
        displayed = [{**entities[u],"position":(np.array(entities[u]["position"])-origin).tolist()} for u in (uid,*peers)]
        sprite = defaults[entities[uid]["prototype"]]["Sprite"]
        state = sprite.get("state") or sprite["layers"][0]["state"]
        frame = np.asarray(Image.open(bm.resource_file(sprite["sprite"])/(state+".png")).convert("RGBA"))
        if uid == 1740:
            assert np.isclose(entities[uid]["yaw"],np.pi)
            frame = np.rot90(frame,2)
        y,x = np.where(frame[:,:32,3]>0)
        frames = [(.001,0)]
        if uid in (1740,6427):
            fitted = next(m for m in library if m["id"]==EMERALD+"OnFlowers")
            delays = fitted["spriteStates"]["icon"]["delays"]
            frames = [(sum(delays[:i])+.001,i%len(delays)) for i in range(len(delays)+1)]
        for seconds,frame_index in frames:
            base = frame[y,x+(32*frame_index if uid==6427 else 0)]
            _,expected = bush_expected(uid,np.column_stack(((x-15.5)/32,(y-15.5)/32)),base,entities,defaults,frame_index)
            # The fractional medal placement puts its edge just .034 source
            # pixels from one witness ray. Magnify each 4x4 patch so all MSAA
            # samples in the tested screen pixel land in the same stock texel.
            for bx,by in sorted(set(zip(x//4*4,y//4*4))):
                center = np.array([(bx+2-16)/32,(16-by-2)/32,0]) - [.5/1024,.5/1024,0]
                group = [{**e,"position":(np.array(e["position"])-center).tolist()} for e in displayed]
                select = (x//4==bx//4)&(y//4==by//4)
                samples = [[int(80+(a-bx-1.5)*32),int(80+(by+1.5-b)*32),c.tolist()]
                           for a,b,c in zip(x[select],y[select],expected[select])]
                result.append(dict(id=f"Bush flower {uid} ({bx},{by})",scale=12.8,
                                   entities=group,seconds=seconds,variants=region["geometryVariants"],samples=samples))
    return result


def neighborhoods(inv):
    for path in (flowers.RESOURCES / "Maps").rglob("*.yml"):
        if not re.search(rb"(?m)^- proto: (?:FoodPoppy|FoodSunflower|RMCHorizonFlower)\r?$", path.read_bytes()):
            continue
        header, records = scene.read_map(path, inv.get("mapPrototypeMigrations"))
        hidden = scene.hidden_container_entities(records)
        targets = {u for u, r in records.items() if r["prototype"] in flowers.FLOWERS}
        assert targets.isdisjoint(hidden)
        world = scene.WorldTransforms(records)
        points = [world.resolve(u) for u in targets]
        local = {}
        for u, record in records.items():
            if u in hidden:
                continue
            x, y, _, root = world.resolve(u)
            if any(root == parent and abs(x-px) <= 1.1 and abs(y-py) <= 1.1 for px, py, _, parent in points):
                local[u] = record
        for u in list(local):
            while (p := records[u]["components"].get("Transform", {}).get("parent")) in records:
                local[p] = records[p]
                u = p
        yield path, header, local, targets


def wall_tube_states(tube):
    tube_states = {}
    for model_file in bm.WORLD_SOURCE.glob("*.yml"):
        raw = model_file.read_bytes()
        if b'poweredLightStates:' not in raw or tube["referenceRsi"].encode() not in raw:
            continue
        for chunk in re.split(rb"(?m)^(?=- type:)", raw):
            if b'poweredLightStates:' in chunk and tube["referenceRsi"].encode() in chunk:
                for state,pose in inventory.load_yaml(chunk)[0]["poweredLightStates"].items():
                    tube_states[state] = {"parts":[{**p,"min":bm.vector(p["min"]),"max":bm.vector(p["max"])}
                                                    for p in pose["parts"]]}
    # Compare the original four padded RSI directions after RMCLightOffsetSystem
    # rotates the local sprite offset into the map. North is the connected Solaris site.
    for state in tube_states:
        src = np.asarray(Image.open(bm.resource_file(tube["referenceRsi"]) / (state+".png")).convert("RGBA"))
        for index, (ox,oy) in enumerate(((.45,-.32),(.5,1.5),(1.45,.7),(-.4,.7))):
            row,col = divmod(index,2)
            rows,cols = np.where(src[row*64:(row+1)*64,col*64:(col+1)*64,3] > 0)
            xs,ys = cols-16+32*ox, rows-16-32*oy
            outside = max(xs)<0 or min(xs)>=32 or max(ys)<0 or min(ys)>=32
            assert outside == (index != 0 and (index,state) != (2,"ptube1")), (state,index,xs.min(),ys.min(),xs.max(),ys.max())
            if state == "tube1" and index == 1:
                assert (min(xs),min(ys),max(xs)+1,max(ys)+1) == (4,-15,28,-10)
    return tube_states


def bush_expected(uid, points, base, instances, defaults, frame_index=0):
    # Connected stock sprites put the bronze medal and the blue vase above
    # their respective loose flowers. The other intersecting sprites sort below.
    layers = {3602: [(6428,4)], 6422: [(3571,13)], 666: [(6428,2),(91,10)], 1740: [(6427,8)],
              6427: [(3601,20)], 6428: [], 91: [], 3601: []}[uid]
    flower = instances[uid]
    expected = base.copy()
    owners = np.full(len(base),uid)
    previous = source_order(flower,defaults[flower["prototype"]]["Sprite"])
    for upper,shared in layers:
        peer = instances[upper]
        sprite = defaults[peer["prototype"]]["Sprite"]
        order = source_order(peer,sprite)
        assert order > previous
        previous = order
        folder = bm.resource_file(sprite["sprite"])
        state = sprite.get("state") or sprite["layers"][0]["state"]
        image = np.asarray(Image.open(folder/(state+".png")).convert("RGBA"))
        assert peer["yaw"] == 0 and image.shape[0]==32
        left = 32*frame_index if image.shape[1]>32 else 0
        image = image[:,left:left+32]
        assert image.shape == (32,32,4)
        dx,dy = np.subtract(flower["position"][:2],peer["position"][:2])
        x,y = np.floor((points+[dx,-dy])*32+16).astype(int).T
        sample = image[y.clip(0,31),x.clip(0,31)]
        foreground = (x>=0)&(x<32)&(y>=0)&(y<32)&(sample[:,3]>0)
        assert foreground.sum() == shared
        expected[foreground] = sample[foreground]
        owners[foreground] = upper
    return owners, expected


def bush_composite(uid, offset, mask, height, rgba, roots, trace, instances, defaults):
    expected_owner, expected = bush_expected(uid,offset[mask],rgba[mask],instances,defaults)
    if uid in (3602,666,6428,91):
        vase = roots[6421]
        x,y,_ = instances[6421]["position"]
        assert np.allclose(vase["translation"],[x+6/64,0,-y-11/64],rtol=0,atol=1e-6)
        assert roots[6428]["extras"]["modelId"] == MEDAL+"OnFlowers"
        assert roots[91]["extras"]["modelId"] == WREATH+"OnFlowers"
    elif uid in (1740,6427,3601):
        assert roots[6427]["extras"]["modelId"] == EMERALD+"OnFlowers"
        assert roots[3601]["extras"]["modelId"] == "CMU3DPlanetFoodPoppyOnMedal"
    else:
        assert roots[1603]["extras"]["modelId"] == MEMORIAL_EDGE
        assert roots[3571]["extras"]["modelId"] == LEANING_BLUE
    nearest = height[mask].copy()
    paint, owners = rgba[mask].copy(), np.full(len(nearest),uid)
    for other,node in roots.items():
        delta = np.subtract(roots[uid]["translation"],node["translation"])
        if uid == other or max(abs(delta[[0,2]])) > 1.5:
            continue
        top, color = trace(node,offset[mask]+delta[[0,2]],highest=True,srgb_factors=True)
        top -= delta[1]
        hit = top > nearest
        nearest[hit], paint[hit], owners[hit] = top[hit], color[hit], other
    return dict(wrongOwner=int((owners!=expected_owner).sum()),
                changedPaint=int(np.any(paint!=expected,axis=1).sum()),
                expectedForeground=int((expected_owner!=uid).sum()), upper=sorted(map(int,set(expected_owner)-{uid})))


def verify_flower_support(roots, trace, instances, defaults):
    checks = []
    yy,xx = np.indices((32,32))
    centers = np.column_stack(((xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32))
    u,v = np.meshgrid((np.arange(7)+.5)/7-.5,(np.arange(7)+.5)/7-.5)
    sub = np.column_stack((u.ravel(),v.ravel()))/32
    for uid,model,hosts in ((91,WREATH+"OnFlowers",(666,)), (1740,WREATH,()), (6428,MEDAL+"OnFlowers",(666,3602)),
                            (6427,EMERALD+"OnFlowers",(1740,)), (3601,"CMU3DPlanetFoodPoppyOnMedal",(6427,))):
        item = instances[uid]
        src = defaults[item["prototype"]]["Sprite"]
        state = src.get("state") or src["layers"][0]["state"]
        image = np.array(Image.open(bm.resource_file(src["sprite"])/(state+".png")).convert("RGBA")).reshape(-1,4)
        if uid == 6427:
            image = image.reshape(32,-1,4)[:,:32].reshape(-1,4)
        ink = image[:,3]>0
        yaw = item["yaw"]
        axes = np.array([[np.cos(yaw),-np.sin(yaw)],[np.sin(yaw),np.cos(yaw)]])
        node = roots[uid]
        assert node["extras"]["modelId"]==model and node["extras"]["matchKind"]=="exact"
        top,color = trace(node,centers@axes,highest=True,srgb_factors=True)
        assert np.array_equal(np.isfinite(top),ink) and np.array_equal(color[ink],image[ink]),uid
        xy = (centers[ink,None]+sub).reshape(-1,2)@axes
        bottom,_ = trace(node,xy,lowest=True)
        support = np.zeros(len(xy))
        for host in hosts:
            delta = np.subtract(node["translation"],roots[host]["translation"])
            height,_ = trace(roots[host],xy+delta[[0,2]],highest=True)
            support = np.maximum(support,height-delta[1])
        gap = bottom-support
        assert np.isfinite(gap).all() and gap.min()>-.00001, (uid,gap.min())
        contacts = np.isclose(gap,0,atol=1e-5)
        assert np.any(contacts&(support==0)) and (not hosts or np.any(contacts&(support>0))),uid
        composite = bush_composite(uid,centers@axes,ink,top,color,roots,trace,instances,defaults)
        assert not composite["wrongOwner"] and not composite["changedPaint"], (uid,composite)
        checks.append(dict(uid=uid,model=model,texels=int(ink.sum()),rays=len(gap),minimumGap=float(gap.min())))
    return checks


def main():
    out = Path(gettempdir()) / "cmu-cut-flower-review"
    out.mkdir(exist_ok=True)
    inv = json.loads((bm.ROOT / "Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    cases = list(neighborhoods(inv))
    nearby = {r["prototype"] for _, _, local, _ in cases for r in local.values() if r["prototype"]}
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"])
    defaults = {p: inventory.component_map(resolver.resolve(p)) for p in nearby}
    library = []
    for path in sorted(bm.WORLD_SOURCE.rglob("*.yml")):
        raw = path.read_bytes()
        if b"sourcePrototypes:" not in raw:
            continue
        chunks = re.split(rb"(?m)^(?=- type:)", raw)
        selected = [inventory.load_yaml(chunk)[0] for chunk in chunks
                    if any(p.decode() in nearby for p in re.findall(rb"(?m)^  - (\w+)\r?$", chunk))]
        if selected:
            poses = {uid for row in selected for uid in row.get("directionalModels", [])}
            for row in selected:
                poses.update(row.get(k) for k in ("alternateFoldModel", "alternateDoorModel"))
            ids = {row["id"] for row in selected}
            for chunk in chunks:
                match = re.search(rb"(?m)^  id: (\w+)\r?$", chunk)
                if match and (uid := match[1].decode()) in poses and uid not in ids:
                    selected.append(inventory.load_yaml(chunk)[0])
                    ids.add(uid)
            library.extend(bm.load_models(path, scene_model_ids=ids, parsed_files=[(path, selected)]))
    if "RMCFlowerVaseBlue" in nearby:
        library.extend(bm.load_models(bm.WORLD_SOURCE/"planet_flower_arrangements.yml",scene_model_ids={LEANING_BLUE,MEMORIAL_EDGE}))
    library.extend(bm.load_models(bm.WORLD_SOURCE/"planet_flower_wreath.yml",scene_model_ids={WREATH+"OnFlowers",MEDAL+"OnFlowers",EMERALD+"OnFlowers","CMU3DPlanetFoodPoppyOnMedal"}))
    models = [m for m in library if m.get("referencePrototype") in flowers.FLOWERS and m["sourcePrototypes"]]
    assert {m["referencePrototype"] for m in models} == flowers.FLOWERS.keys()
    expected = {}
    for model in models:
        p = model["referencePrototype"]
        sprite = defaults[p]["Sprite"]
        assert sprite["sprite"] == model["referenceRsi"] and model["referenceState"] == sprite["state"]
        expected[p] = np.asarray(Image.open(bm.resource_file(sprite["sprite"]) / (sprite["state"]+".png")).convert("RGBA")).reshape(-1,4)
    fixture = out / "catalog.json"
    companions = [m for m in library if m["id"] in (MEDAL, EMERALD, WREATH)]
    assert len(companions) == 3
    sheet = next(m for m in library if m["id"] == "CMU3DBedsheetBrown")
    tube = next(m for m in library if m["id"] == "CMU3DWallTubeLight")
    fixture.write_text(json.dumps(dict(models=[*models, *companions, sheet], parents={}, staticModels=True,
                                       spritePoses=[*models, *companions], potencyScale=1.5, flowerLinen=sheet["parts"],
                                       wallTubeStates=wall_tube_states(tube))))
    subprocess.run(["pwsh", "-NoProfile", "-File", str(Path(__file__).with_name("planet-scenery") /
                    "check_live_catalog.ps1"), str(fixture)], check=True)
    yy, xx = np.mgrid[:32,:32]
    xy = np.column_stack(((xx.ravel()-15.5)/32, (yy.ravel()-15.5)/32))
    counts = Counter()
    report = []
    for path, header, local, targets in cases:
        region = scene.build_scene(header, local, inv, library, defaults)
        region["map"]["path"] = str(path)
        region["tiles"] = []
        world = scene.WorldTransforms(local, defaults)
        by_uid = {e["id"]: e for e in region["instances"]}
        for flower, lower, overlap in ((666, 6421, 5), (24301, 495, 92)):
            if flower not in targets:
                continue
            stock = []
            for uid in (flower, lower):
                entity = by_uid[uid]
                sprite = {**defaults[entity["prototype"]]["Sprite"], **local[uid]["components"].get("Sprite", {})}
                image = Image.open(bm.resource_file(sprite["sprite"]) / (sprite["state"]+".png")).convert("RGBA")
                assert image.size == (32, 32) and (sprite.get("noRot") or entity["yaw"] == 0)
                stock.append((source_order(entity, sprite), image))
            assert stock[0][0] > stock[1][0]
            dx, dy = np.subtract(by_uid[lower]["position"][:2], by_uid[flower]["position"][:2])
            lower_frame = Image.new("RGBA", (32, 32))
            lower_frame.alpha_composite(stock[1][1], (round(dx*32), round(-dy*32)))
            shared = (np.asarray(lower_frame)[:,:,3] > 0) & (np.asarray(stock[0][1])[:,:,3] > 0)
            composite = np.asarray(Image.alpha_composite(lower_frame, stock[0][1]))
            assert shared.sum() == overlap and np.array_equal(composite[shared], np.asarray(stock[0][1])[shared])
        for whole in (False, True):
            glb = out / f"{path.stem}-{whole}.glb"
            raw, _ = export_region(region, library, [0,0,0], 10000, False, False, whole_scene=whole)
            glb.write_bytes(raw)
            roots, trace = placed_meshes(glb)
            assert targets <= roots.keys()
            if path.stem == "USSBushMultiZ1":
                support = verify_flower_support(roots,trace,by_uid,defaults)
                (out/f"flower-support-{whole}.json").write_text(json.dumps(support,indent=2))
            for uid in sorted(targets):
                root = roots[uid]
                p = local[uid]["prototype"]
                x, y, yaw, _ = world.resolve(uid)
                extras = root["extras"]
                fitted_poppy = path.stem == "USSBushMultiZ1" and uid == 3601
                assert extras["matchKind"] == "exact" and extras["modelId"] == "CMU3DPlanet" + p + ("OnMedal" if fitted_poppy else "")
                assert np.isclose(extras["renderYaw"], yaw, atol=1e-6)
                c, s = np.cos(yaw), np.sin(yaw)
                offset = xy @ [[c,-s],[s,c]]
                position = np.array(root["translation"])
                assert np.allclose(position[[0,2]], [x,-y], atol=1e-6, rtol=0), (path.stem, uid, position, x, y)
                height, rgba = trace(root, offset,srgb_factors=fitted_poppy)
                mask = expected[p][:,3] > 0
                assert np.array_equal(np.isfinite(height), mask) and np.array_equal(rgba[mask], expected[p][mask]), uid
                obscured = {}
                for other, node in roots.items():
                    if other == uid:
                        continue
                    delta = position - np.array(node["translation"])
                    if max(abs(delta[[0,2]])) > 1.5:
                        continue
                    neighbor_height, _ = trace(node, offset[mask] + delta[[0,2]])
                    n = int((neighbor_height >= height[mask] + delta[1] - 1e-6).sum())
                    if n:
                        obscured[f"{other} {local[other]['prototype']}"] = n
                if p == "FoodSunflower" and uid == 24301:
                    assert np.isclose(position[1], .576) and {27612,4429} <= roots.keys()
                    assert roots[27612]["extras"]["layoutAlignment"] == "room side of adjacent wall"
                    # Seen from the room the fitting must still stand in front of the wall.
                    probe = np.array([[.34,2.31]])
                    fitting,_ = trace(roots[27612],probe,front=True,highest=True)
                    panel,_ = trace(roots[4429],probe,front=True,highest=True)
                    clearance = fitting[0] + roots[27612]["translation"][2] - panel[0] - roots[4429]["translation"][2]
                    assert 0 < clearance <= 1/512+1e-5, clearance
                record = dict(map=path.stem, uid=uid, flower=p, height=round(float(position[1]),5),
                              painted=int(mask.sum()), obscured=obscured)
                if p == "RMCHorizonFlower" or path.stem == "USSBushMultiZ1" and uid == 666:
                    record["stockComposite"] = bush_composite(uid, offset, mask, height, rgba, roots, trace, by_uid, defaults)
                if whole:
                    assert record in report, record
                    counts[p] += 1
                else:
                    report.append(record)
    assert counts == {"FoodPoppy":9, "FoodSunflower":2, "RMCHorizonFlower":2}, counts
    (out / "placements.json").write_text(json.dumps(report, indent=2))
    for row in report:
        print(row)
    failures = [row for row in report if "stockComposite" in row and
                (row["stockComposite"]["wrongOwner"] or row["stockComposite"]["changedPaint"])]
    failures.extend(row for row in report if "stockComposite" not in row and row["obscured"])
    assert not failures, failures


if __name__ == "__main__":
    main()
