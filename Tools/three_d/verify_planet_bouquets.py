"""Compare both exported memorial sites to the rotated original icons and grave surfaces."""
from pathlib import Path
import json
import numpy as np
from PIL import Image

from planet_placed_glb_check import placed_meshes
from build_models import resource_file


def check(file, bid, gid, name):
    roots, trace = placed_meshes(file)
    flower, grave = roots[bid], roots[gid]
    src = np.array(Image.open(resource_file(f"_RMC14/Objects/Misc/Bouqets/{name}.rsi")/"icon.png").convert("RGBA"))
    expected = np.rot90(src, -1).reshape(-1, 4)
    y, x = np.indices((32, 32))
    rays = np.column_stack((x.ravel()-15.5, y.ravel()-15.5))/32
    top, rgba = trace(flower, rays, highest=True, srgb_factors=True)
    painted = expected[:, 3] > 0
    errors = np.count_nonzero(np.any(rgba[painted] != expected[painted], axis=1))
    extra = np.count_nonzero(rgba[~painted, 3])
    offset = np.subtract(flower["translation"], grave["translation"])
    soil, _ = trace(grave, rays[painted]+offset[[0,2]], highest=True)
    clearance = offset[1] - soil
    print(file, int(painted.sum()), errors, extra, float(clearance.min()), int((clearance < 0).sum()))
    assert errors == extra == 0
    assert abs(clearance.min()-.002) < .00001


if __name__ == "__main__":
    import sys
    for bid, gid, name in [(6851,6043,"funeral"), (42988,38122,"poppy")]:
        for whole in (False, True):
            check(Path(sys.argv[1])/f"{bid}{whole}.glb", bid, gid, name)
