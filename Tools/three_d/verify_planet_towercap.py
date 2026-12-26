"""Replay saved tower-cap logs against their source, Solaris tray and Varadero crate."""
from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_towercap as author
import build_models as bm
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def check():
    out = Path(gettempdir()) / "cmu-towercap-review"
    out.mkdir(exist_ok=True)
    log, = bm.load_models(author.MODELS)
    tray, = bm.load_models(bm.WORLD_SOURCE / "garrison_interiors.yml", scene_model_ids={"CMU3DHydroponicsTray"})
    crate_model, = bm.load_models(bm.WORLD_SOURCE / "cmu_map_storage_crates.yml", scene_model_ids={"CMU3DMapStorageCrateConstruction"})
    library = [log, tray, crate_model]
    fixture = out / "catalog.json"
    fixture.write_text(json.dumps(dict(models=library, parents={}, staticModels=True, spritePoses=[log],
                                      potencyScale=1.5, trayOverlap=True, crateOverlap=crate_model["spriteStates"]["open"]["frames"][0]["parts"])))
    subprocess.run(["pwsh", "-NoProfile", "-File", str(Path(__file__).with_name("planet-scenery") / "check_live_catalog.ps1"),
                    str(fixture)], check=True)
    inv = json.loads((bm.ROOT / "Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    storage = json.loads((bm.ROOT / "Tools/three_d/generated/all-maps/round-start-storage.json").read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]["entity"])
    defaults = {p: inventory.component_map(resolver.resolve(p)) for p in ("Log", "CMHydroponicsTray", "RMCCrateConstruction")}
    sprite = defaults["Log"]["Sprite"]
    assert sprite["drawdepth"] == "Items" and not sprite["noRot"]
    assert defaults["CMHydroponicsTray"]["Sprite"].get("drawdepth", "Objects") == "Objects"
    assert defaults["RMCCrateConstruction"]["Sprite"].get("drawdepth", "Objects") == "Objects"
    expected = np.asarray(Image.open(bm.resource_file(sprite["sprite"]) / "produce.png").convert("RGBA")).reshape(-1, 4)
    mask = expected[:, 3] > 0
    yy, xx = np.mgrid[:32, :32]
    xy = np.column_stack(((xx.ravel() - 15.5) / 32, (yy.ravel() - 15.5) / 32))
    counts = Counter()
    for path in (author.RESOURCES / "Maps").rglob("*.yml"):
        if b"\n- proto: Log\r" not in (raw := path.read_bytes()) and b"\n- proto: Log\n" not in raw:
            continue
        header, records = scene.read_map(path, inv.get("mapPrototypeMigrations"))
        logs = {uid for uid, record in records.items() if record["prototype"] == "Log"}
        assert all(records[uid]["components"].keys() == {"Transform"} for uid in logs)
        world = scene.WorldTransforms(records, defaults)
        positions = {world.resolve(uid)[:2] for uid in logs}
        selected = {uid: r for uid, r in records.items() if uid in logs or {"Map", "MapGrid"}.intersection(r["components"])
                    or r["prototype"] in defaults and world.resolve(uid)[:2] in positions}
        region = scene.build_scene(header, selected, inv, library, defaults)
        region["map"]["path"] = str(path)
        region["tiles"] = []
        if 20663 in logs:
            assert selected[21167]["components"]["EntityStorage"]["open"]
            crate = defaults["RMCCrateConstruction"]
            crate_rsi = bm.resource_file(crate["Sprite"]["sprite"])
            base = Image.open(crate_rsi / (crate["Sprite"]["layers"][0]["state"] + ".png")).convert("RGBA")
            lid = Image.open(crate_rsi / (crate["EntityStorageVisuals"]["stateDoorOpen"] + ".png")).convert("RGBA")
            composite = Image.alpha_composite(base, lid)
            assert np.all(np.asarray(composite).reshape(-1, 4)[mask, 3] > 0)
            Image.alpha_composite(composite, Image.fromarray(expected.reshape(32, 32, 4))).save(out / "varadero-open-crate-and-log.png")
        for whole in (False, True):
            file = out / f"{path.stem}-{whole}.glb"
            raw, _ = export_region(region, library, [0, 0, 0], 10000, False, False, whole_scene=whole)
            file.write_bytes(raw)
            roots, trace = placed_meshes(file)
            for uid in logs:
                root = roots[uid]
                x, y, yaw, _ = world.resolve(uid)
                c, s = np.cos(yaw), np.sin(yaw)
                samples = xy @ [[c, -s], [s, c]]
                height, rgba = trace(root, samples)
                assert np.allclose(np.array(root["translation"])[[0, 2]], [x, -y])
                assert np.array_equal(mask, np.isfinite(height)) and np.array_equal(rgba[mask], expected[mask])
                if uid == 20663:
                    crate_height, _ = trace(roots[21167], samples)
                    crate_height += roots[21167]["translation"][1]
                    hidden_before = np.count_nonzero(mask & (crate_height >= height))
                    assert hidden_before == 23 and np.isclose(root["translation"][1], .4395)
                    assert np.all(crate_height[mask] < height[mask] + root["translation"][1])
                    print(path.stem, "whole" if whole else "region", hidden_before, "previously obscured crate pixels; now 0")
                if uid == 24442:
                    tray_height, _ = trace(roots[1625], samples)
                    tray_height += roots[1625]["translation"][1]
                    hidden_before = int(np.count_nonzero(mask & (tray_height >= height)))
                    assert hidden_before > 0
                    assert np.all(height[mask] + root["translation"][1] > tray_height[mask])
                    print(path.stem, "whole" if whole else "region", hidden_before, "previously obscured tray pixels; now 0")
                if whole:
                    counts[path.stem] += 1
        scene.apply_round_start_storage(path, path.relative_to(bm.ROOT).as_posix(), records, storage)
        stored_logs = logs & scene.hidden_container_entities(records)
        assert stored_logs == ({20663} if path.stem == "VaraderoMultiZ0" else set())
        if stored_logs:
            assert 20663 in records[21167]["components"]["ContainerContainer"]["containers"]["entity_storage"]["ents"]
        # The selected records reference the same entities whose membership was updated.
        round_start = scene.build_scene(header, selected, inv, library, defaults)
        round_start["map"]["path"] = str(path)
        round_start["tiles"] = []
        for whole in (False, True):
            file = out / f"{path.stem}-round-start-{whole}.glb"
            raw, _ = export_region(round_start, library, [0, 0, 0], 10000, False, False, whole_scene=whole)
            file.write_bytes(raw)
            roots, _ = placed_meshes(file)
            assert logs.intersection(roots) == logs - stored_logs
            if stored_logs:
                assert 21167 in roots
        print(path.stem, len(logs - stored_logs), "round-start logs visible in each export")
    assert counts == {"SolarisRidgeMultiZ0": 3, "VaraderoMultiZ0": 9}, counts
    print(dict(counts), int(mask.sum()) * sum(counts.values()), "matched source samples per export")


if __name__ == "__main__":
    check()
