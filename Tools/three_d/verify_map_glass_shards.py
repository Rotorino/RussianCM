"""Check saved, seeded and live-selected glass at the two Fort McNeil rod piles."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np
from PIL import Image

import build_models as bm
import inventory
import scene
from author_planet_ice_shards import ART, LAYER, RSI, STATES
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def check_bosenmori(out, catalog, defaults, shards, sources):
    receipt = bm.ROOT / "Tools/three_d/generated/bosenmori-shard-stock-layers.json"
    stock = json.loads(receipt.read_bytes())
    path = bm.ROOT / stock["map"]
    assert sha256(path.read_bytes()).hexdigest() == stock["sourceSha256"]
    header, records = scene.read_map(path)
    live = {row["saved"]: row for row in stock["captured"]}
    assert live.keys() == {uid for uid, r in records.items() if r["prototype"] == "CMShardGlass"}
    capture = json.loads((bm.ROOT / "Tools/three_d/generated/all-maps/round-start-storage.json").read_bytes())
    scene.apply_round_start_storage(path, stock["map"], records, capture)
    hidden = {uid for uid, row in live.items() if row["contained"] and not row["showContents"]}
    hosts = {row["host"] for row in capture["maps"][stock["map"]]["stored"] if row["uid"] in hidden}
    records = {uid: r for uid, r in records.items() if uid in live or uid in hosts
               or {"Map", "MapGrid"}.intersection(r["components"])}
    saved = scene.build_scene(header, records, catalog, shards, defaults)
    assert all(e["modelId"] is None for e in saved["instances"] if e["id"] in live)
    selected = deepcopy(records)
    for uid, row in live.items():
        layer, = row["layers"]
        assert row["visible"] and (row["offsetX"], row["offsetY"]) == (0, 0)
        assert layer["rsi"] == "/Textures/" + RSI and layer["state"] in STATES and layer["color"] == "#FFFFFFFF"
        assert layer["visible"] and not layer["shaderCopy"] and layer["frame"] == 0
        selected[uid]["components"]["RandomSprite"] = {"selected": {LAYER: [layer["state"], None]}}
    resolved = scene.build_scene(header, selected, catalog, shards, defaults)
    resolved["instances"] = [e for e in resolved["instances"] if e["id"] in live]
    resolved.update(tiles=[], sourceDecals={})
    resolved["map"]["path"] = stock["map"]
    y, x = np.indices((32, 32))
    local = np.column_stack(((x.ravel()-15.5)/32, (15.5-y.ravel())/32))
    checks = []
    for whole in (False, True):
        raw, _ = export_region(resolved, shards, [0, 0, 0], 10000, False, False, whole_scene=whole)
        file = out / f"bosenmori-captured-{whole}.glb"
        file.write_bytes(raw)
        roots, trace = placed_meshes(file)
        assert roots.keys() == live.keys() - hidden
        painted = 0
        for uid, node in roots.items():
            layer = live[uid]["layers"][0]
            matrix = np.array(layer["matrix"])
            world_xy = local @ matrix[:4].reshape(2, 2) + matrix[4:]
            origin = np.array(node["translation"])[[0,2]]
            depth, color = trace(node, world_xy * [1, -1] - origin, highest=True, srgb_factors=True)
            source = sources[layer["state"]].reshape(-1, 4)
            mask = source[:,3] > 0
            assert node["extras"]["randomSpriteState"] == layer["state"]
            assert np.array_equal(np.isfinite(depth), mask) and np.array_equal(color[mask], source[mask]), (uid, whole)
            painted += int(mask.sum())
        checks.append(dict(whole=whole, placements=len(roots), paintedPixels=painted, sha256=sha256(raw).hexdigest()))
    report = dict(nativeCaptureSha256=sha256(receipt.read_bytes()).hexdigest(), hiddenAtRoundStart=sorted(hidden),
                  stockLayersCompared=len(live), exports=checks)
    (out / "bosenmori-replay.json").write_text(json.dumps(report, indent=2) + "\n")


def check(out, compiled_client=False):
    out.mkdir(parents=True, exist_ok=True)
    surfaces = out / "surfaces"
    surfaces.mkdir(exist_ok=True)
    for file in (ART, bm.WORLD_SOURCE / "cmu_map_looserods_surfaces.yml"):
        shutil.copyfile(file, surfaces / file.name)
    bm.surfaces.SOURCE = surfaces
    bm.surfaces.load_surfaces.cache_clear()
    shards = bm.load_models(bm.WORLD_SOURCE / "cmu_map_glass_shards.yml")
    rods = bm.load_models(bm.WORLD_SOURCE / "cmu_map_loose_rods.yml")
    models = shards + rods
    ids = {m["referenceState"]: m["id"] for m in shards}
    assert ids.keys() == set(STATES) and ids["large"] == "CMU3DReduxCMShardGlass"
    if compiled_client:
        prototype = "CMShardGlass"
        cases = [dict(id=prototype, rsi=RSI, state=state, expected="GroundEffect", layerRsi=True)
                 for state in STATES]
        cases.append(dict(id=prototype, rsi="other.rsi", state="large", expected="None", layerRsi=True))
        fixture = out / "catalog.json"
        fixture.write_text(json.dumps(dict(models=shards, parents={}, fog=[], sourceCases=cases,
                                           trees=[dict(id=prototype, layer=LAYER, rsi=RSI, states=STATES)])))
        subprocess.run(["pwsh", "-NoProfile", "-File", str(Path(__file__).with_name("planet-scenery")
                        / "check_live_catalog.ps1"), str(fixture)], check=True)
    sources = {state: np.array(Image.open(bm.resource_file(RSI) / (state + ".png")).convert("RGBA"))
               for state in STATES}
    catalog = json.loads((bm.ROOT / "Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    path = next((bm.ROOT / "Content.CMU/Resources/Maps").rglob("FortMcNeilMultiZ0.yml"))
    relative = path.relative_to(bm.ROOT).as_posix()
    header, records = scene.read_map(path)
    pairs = ((7802, 7805), (7931, 8178))
    # World positions sampled from the four live sprite layers with a north-up eye.
    stock_xy = {7802: (65.53655, 46.76827), 7805: (65.34938, 46.377453),
                7931: (50.525505, 35.39445), 8178: (50.151978, 35.28954)}
    rod_sprite = np.asarray(Image.open(bm.resource_file("_RMC14/Objects/Materials/parts.rsi")
                                       / "rods.png").convert("RGBA"))
    rod_y, rod_x = np.nonzero(rod_sprite[:32, :32, 3])
    rod_samples = np.column_stack((rod_x - 15.5, 15.5 - rod_y)) / 32
    targets = {u for pair in pairs for u in pair}
    records = {u: r for u, r in records.items() if u in targets or {"Map", "MapGrid"}.intersection(r["components"])}
    prototypes = inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"]
    resolver = inventory.Resolver(prototypes)
    defaults = {proto: inventory.component_map(resolver.resolve(proto))
                for proto in {records[u]["prototype"] for u in targets}}

    def build(state=None, seed=None):
        selected = deepcopy(records)
        for _, uid in pairs:
            assert selected[uid]["prototype"] == "CMShardGlass" and "RandomSprite" not in selected[uid]["components"]
            if state is not None:
                selected[uid]["components"]["RandomSprite"] = {"selected": {LAYER: [state, None]}}
        level = scene.build_scene(header, selected, catalog, models, defaults,
                                  scenery_preview=(seed, relative) if seed is not None else None)
        level["instances"] = [e for e in level["instances"] if e["id"] in targets]
        level["tiles"] = []
        level["map"]["path"] = relative
        return level

    def owners(level):
        return {e["id"]: e for e in level["instances"]}

    for value in (None, "unknown"):
        unresolved = owners(build(value))
        assert all(unresolved[u]["modelId"] is None for _, u in pairs)
    seeded = owners(build(seed=0))
    assert seeded == owners(build(seed=0))
    assert all(seeded[u]["matchKind"] == "scenery-preview" and
               seeded[u]["modelId"] == ids[seeded[u]["referenceState"]] for _, u in pairs)
    y, x = np.indices((32, 32))
    uv = np.column_stack(((x.ravel()-15.5)/32, (y.ravel()-15.5)/32))
    checks = []
    for state in STATES:
        data = build(state)
        entries = owners(data)
        assert all(entries[u]["modelId"] == ids[state] for _, u in pairs)
        for whole in (False, True):
            blob, _ = export_region(data, models, [0, 0, 0], 10000, False, False, whole_scene=whole)
            file = out / f"{state}-{'whole' if whole else 'region'}.glb"
            file.write_bytes(blob)
            roots, trace = placed_meshes(file)
            assert roots.keys() == targets, [(u, e) for u, e in entries.items() if u not in roots]
            for rod, uid in pairs:
                entry = entries[uid]
                angle = entry.get("renderYaw", entry["yaw"])
                c, s = np.cos(angle), np.sin(angle)
                sample = uv @ [[c,-s],[s,c]]
                node = roots[uid]
                assert node["extras"]["modelId"] == ids[state]
                z, rgba = trace(node, sample, highest=True, srgb_factors=True)
                reference = sources[state].reshape(-1,4)
                mask = reference[:,3] > 0
                assert np.array_equal(np.isfinite(z), mask) and np.array_equal(rgba[mask], reference[mask]), (uid,state)
                under, _ = trace(node, sample, underside=True)
                assert not np.isfinite(under).any()
                origin = np.array(node["translation"])
                rod_origin = np.array(roots[rod]["translation"])
                assert np.allclose(origin[[0,2]] * [1,-1], stock_xy[uid], rtol=0, atol=1e-4)
                assert np.allclose(rod_origin[[0,2]] * [1,-1], stock_xy[rod], rtol=0, atol=1e-4)
                # Shard and rod share draw depth. The shard draws in front at both sites.
                world_xy = rod_samples + stock_xy[rod]
                shard_xy = (world_xy - stock_xy[uid]) * [32, -32] + 16
                col, row = np.floor(shard_xy).astype(int).T
                inside = (col >= 0) & (col < 32) & (row >= 0) & (row < 32)
                stock_front = np.zeros(len(rod_samples), dtype=bool)
                stock_front[inside] = sources[state][row[inside], col[inside], 3] > 0
                world_xz = world_xy * [1, -1]
                sz, _ = trace(node, world_xz - origin[[0,2]], highest=True)
                rz, _ = trace(roots[rod], world_xz - rod_origin[[0,2]], highest=True)
                assert np.isfinite(rz).all()
                assert np.array_equal(sz + origin[1] > rz + rod_origin[1] + 1e-5, stock_front), (rod, state)
                rod_z, _ = trace(roots[rod], sample + origin[[0,2]] - rod_origin[[0,2]], highest=True)
                shared = mask & np.isfinite(rod_z)
                clearances = z[shared] + origin[1] - rod_z[shared] - rod_origin[1]
                checks.append(dict(uid=uid, rod=rod, state=state, whole=whole, painted=int(mask.sum()),
                                   shared=int(shared.sum()), above=int((clearances>0).sum()),
                                   below=int((clearances<0).sum()), tied=int((abs(clearances)<1e-6).sum())))
    report = dict(sourceMap=path.relative_to(bm.ROOT).as_posix(), sourceMapSha256=sha256(path.read_bytes()).hexdigest(),
                  selected=checks, seeded={str(u):seeded[u]["referenceState"] for _,u in pairs})
    (out/"review.json").write_text(json.dumps(report,indent=2)+"\n")
    check_bosenmori(out, catalog, defaults, shards, sources)
    print(f"{len(checks)} shard placements checked across both exporters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compiled-client", action="store_true", help="Also check the headless client catalog and visible sprite layers")
    args = parser.parse_args()
    check(args.output, args.compiled_client)
