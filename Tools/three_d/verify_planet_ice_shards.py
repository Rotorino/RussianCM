"""Replay unchosen saves, explicit size selections, and the alpha on both faces."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import gettempdir

import numpy as np
from PIL import Image

import author_planet_ice_shards as ice
from author_planet_terrain_flora import GLB_STAGE, RESOURCES
import build_models as bm
from coverage import presentation_target
from export_scene import export_region
import inventory
from planet_placed_glb_check import placed_meshes
import scene


def check():
    out = Path(gettempdir()) / "cmu-ice-shard-review"
    art = out / "art"
    art.mkdir(parents=True, exist_ok=True)
    shutil.copy(ice.ART, art)
    bm.surfaces.SOURCE = art
    ice.main(check=True)
    models = bm.load_models(ice.MODELS)
    inv = json.loads((bm.ROOT / "Tools/three_d/generated/all-maps/inventory.json").read_bytes())
    proto = "RMCShardIce"
    entry, = [p for p in inv["prototypes"] if p["id"] == proto]
    assert presentation_target(entry, models) == "conditional-mineral-model"
    assert presentation_target(entry, models[1:]) == "geometry-review"
    defaults = {proto: {"Sprite": entry["sprite"], "RandomSprite": {"available": entry["randomSpriteChoices"]}}}
    source = {s: np.asarray(Image.open(bm.resource_file(ice.RSI)/(s+".png")).convert("RGBA")).reshape(-1, 4)
              for s in ice.STATES}
    yy, xx = np.mgrid[:32, :32]
    xy = np.column_stack(((xx.ravel()-15.5)/32, (yy.ravel()-15.5)/32))

    def compare(root, trace, state, yaw):
        c, s = np.cos(yaw), np.sin(yaw)
        points = xy @ [[c, -s], [s, c]]
        height, color = trace(root, points)
        mask = source[state][:, 3] > 0
        assert np.array_equal(np.isfinite(height), mask) and np.array_equal(color[mask], source[state][mask]), state
        back, _ = trace(root, points, underside=True)
        assert not np.isfinite(back).any(), state

    for m in models:
        roots, trace = placed_meshes(GLB_STAGE/(m["id"]+".glb"), standalone=True)
        compare(roots[None], trace, m["referenceState"], 0)
    path, = (RESOURCES / "Maps").rglob("ShivasSnowballMultiZ0.yml")
    header, records = scene.read_map(path)
    shards = {u:r for u,r in records.items() if r["prototype"] == proto}
    assert len(shards) == 5 and all(r["components"].keys() == {"Transform"} for r in shards.values())
    grids = {u:r for u,r in records.items() if {"Map","MapGrid"}.intersection(r["components"])}
    def build(targets, preview=None):
        region = scene.build_scene(header, {**grids, **targets}, inv, models, defaults, scenery_preview=preview)
        region["instances"] = [e for e in region["instances"] if e["id"] in targets]
        assert {e["id"] for e in region["instances"]} == targets.keys()
        region["map"]["path"] = str(path)
        region["tiles"] = []
        return region
    saved = build(shards)
    assert all(e["modelId"] is None and e["unsupportedState"] == "Random sprite selection is not saved"
               for e in saved["instances"])
    preview = build(shards, (72, path.name))
    assert all(e["matchKind"] == "scenery-preview" and e["referenceState"] in ice.STATES for e in preview["instances"])
    posed = deepcopy(shards)
    for r, state in zip(posed.values(), (*ice.STATES, "unknown")):
        r["components"]["RandomSprite"] = {"selected": {ice.LAYER: [state, None]}}
    region = build(posed)
    by_state = {m["referenceState"]: m["id"] for m in models}
    for e in region["instances"]:
        state = posed[e["id"]]["components"]["RandomSprite"]["selected"][ice.LAYER][0]
        assert e["modelId"] == by_state.get(state)
    region["instances"] = [e for e in region["instances"] if e["modelId"]]
    for whole in (False, True):
        raw, _ = export_region(region, models, [0,0,0], 10000, False, False, whole_scene=whole)
        file = out / f"selected-{whole}.glb"
        file.write_bytes(raw)
        roots, trace = placed_meshes(file)
        for e in region["instances"]:
            compare(roots[e["id"]], trace, e["referenceState"], e["yaw"])
    cases = [dict(id=proto, rsi=ice.RSI, state=s, expected="GroundEffect", layerRsi=True) for s in ice.STATES]
    cases.append(dict(id=proto, rsi="other.rsi", state="large", expected="None", layerRsi=True))
    fixture = out/"catalog.json"
    fixture.write_text(json.dumps(dict(models=models, parents={}, fog=[], sourceCases=cases,
                            trees=[dict(id=proto, layer=ice.LAYER, rsi=ice.RSI, states=ice.STATES)])))
    subprocess.run(["pwsh","-NoProfile","-File",str(Path(__file__).with_name("planet-scenery")/"check_live_catalog.ps1"),str(fixture)],check=True)
    print("Five unselected saves; four selected arrangements; 97 source pixels per export, zero extra underside samples.")


if __name__ == "__main__":
    check()
