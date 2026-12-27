"""Compare fitted saved planter assemblies against both independent placed poses."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import author_planet_concrete_planter as author
import build_models as bm
import export_scene
from planet_concrete_contacts import RUNS
from planet_placed_glb_check import placed_meshes


def verify(models, scenes):
    image = Image.open(bm.resource_file(author.RSI) / "planter.png").convert("RGBA")
    source = np.asarray(image).reshape(-1, 4)
    opaque = source[:, 3] > 0
    runs = np.zeros((64, 32), bool)
    for top, bottom, spans in RUNS:
        for left, right in spans:
            runs[top:bottom, left:right] = True
    assert np.array_equal(runs.ravel(), opaque)
    y, x = np.mgrid[:64, :32]
    xy = np.column_stack(((x.ravel()-15.5)/32, (y.ravel()-47.5)/32))
    counts = [0, 0, 0]
    with TemporaryDirectory() as tmp:
        for path in scenes:
            data = json.loads(path.read_bytes())
            pots = [e for e in data["instances"] if e.get("modelId") == author.MODEL]
            peers = [e for e in data["instances"] if "/planter/" in e.get("geometryKey", "")]
            if not pots:
                continue
            pairs = []
            for peer in peers:
                candidates = [p for p in pots if abs(p["position"][0]-peer["position"][0]) <= .5
                              and -.09 <= peer["position"][1]-p["position"][1] <= 1.09]
                pot, = candidates
                pairs.append((pot["id"], peer["id"]))
            counts[0] += len(pots)
            counts[1] += len(pairs)
            group = pots + peers
            for whole in (False, True):
                def replay(instances):
                    scene = dict(data, instances=instances, tiles=[], sourceDecals={})
                    raw, _ = export_scene.export_region(scene, models, [0,0,0], 10000,
                                                        False, False, whole_scene=whole)
                    output = Path(tmp)/"review.glb"
                    output.write_bytes(raw)
                    return placed_meshes(output)

                original, before = replay([{k:v for k,v in i.items() if k != "geometryKey"} for i in group])
                roots, trace = replay(group)
                assert set(roots) == set(original) == {i["id"] for i in group}
                for uid, root in roots.items():
                    assert root["translation"] == original[uid]["translation"]
                    assert root["rotation"] == original[uid]["rotation"]
                paint = {}
                for pot in pots:
                    uid = pot["id"]
                    assert pot["renderYaw"] == 0
                    height, rgba = trace(roots[uid], xy)
                    assert np.array_equal(np.isfinite(height), opaque)
                    assert np.array_equal(rgba[opaque], source[opaque])
                    paint[uid] = height, rgba
                for uid, other in pairs:
                    height, rgba = paint[uid]
                    delta = np.subtract(roots[other]["translation"], roots[uid]["translation"])
                    points = xy - delta[[0, 2]]
                    old, color = before(original[other], points, srgb_factors=True)
                    new, adjusted = trace(roots[other], points, srgb_factors=True)
                    bottom, _ = trace(roots[other], points, lowest=True)
                    assert not np.any(opaque & (bottom + delta[1] < height))
                    front = delta[2] > 0
                    visible = np.isfinite(old) & (front | ~opaque)
                    target = np.where(visible[:, None], color, source)
                    actual = np.where((new+delta[1] > height)[:, None], adjusted, rgba)
                    mask = opaque | np.isfinite(old)
                    assert np.array_equal(mask, opaque | np.isfinite(new))
                    assert np.array_equal(target[mask], actual[mask]), (path, uid, other, whole)
                    counts[2] += int(mask.sum())
    return tuple(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", type=Path)
    parser.add_argument("scenes", nargs="+", type=Path)
    args = parser.parse_args()
    result = verify(bm.load_models(args.models), args.scenes)
    print("Planters, contacts and composited samples", result)
    assert result == (127, 44, 141926)
