"""Check the four Bosenmori garden ornaments in regional and whole-scene GLBs."""
import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import build_models as bm
from author_planet_environment_props import FLAMINGO_RSI, OUTPUT
from export_scene import export_region
from planet_placed_glb_check import placed_meshes

# Saved ground grid position, original sprite offset, yaw and RSI frame.
CASES = {
    44073: ((61.5, 69.5), (1/32, 14/32), 0, 0),
    48076: ((99.5, 103.5), (0, .5), 0, 0),
    48077: ((104.5, 104.5), (0, .5), 0, 0),
    48115: ((102.5, 105.5), (15/32, 0), 3*math.pi/4, 6),
}


def verify(scene, models):
    selected = [entity for entity in scene["instances"] if entity.get("prototype") == "RMCPlanter"]
    assert len(selected) == 4 and {e["id"] for e in selected} == CASES.keys()
    data = dict(scene, instances=selected, tiles=[], tilePalette={}, sourceDecals={})
    with Image.open(bm.resource_file(FLAMINGO_RSI) / "flamingo.png") as sheet:
        source = np.asarray(sheet.convert("RGBA"))
    v, u = np.indices((32, 32))
    rays = np.column_stack(((u.ravel()-15.5)/32, (31.5-v.ravel())/32))
    with TemporaryDirectory() as tmp:
        output = Path(tmp) / "garden.glb"
        for whole in (False, True):
            raw, _ = export_region(data, models, [90,90,0], 60, False, False, whole_scene=whole)
            output.write_bytes(raw)
            roots, trace = placed_meshes(output)
            assert roots.keys() == CASES.keys()
            for uid, root in roots.items():
                (x,y), (dx,dy), yaw, frame = CASES[uid]
                assert np.allclose(root["translation"], [x+dx, 0, -y-dy], atol=1e-6, rtol=0)
                assert math.isclose(root["extras"]["sourceYaw"], yaw, abs_tol=1e-7)
                assert root["rotation"] == [0,0,0,1]
                row, col = divmod(frame, source.shape[1] // 32)
                rgba = source[row*32:row*32+32, col*32:col*32+32].reshape(-1,4)
                depth, actual = trace(root, rays, front=True, highest=True)
                painted = rgba[:,3] > 0
                assert np.array_equal(np.isfinite(depth), painted), (whole, uid)
                assert np.array_equal(actual[painted], rgba[painted]), (whole, uid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="BosenmoriBashoMultiZ0 scene JSON")
    args = parser.parse_args()
    verify(json.loads(args.scene.read_bytes()), bm.load_models(OUTPUT))
    print("All four flamingos matched their original frame, position and saved yaw in both exports.")
