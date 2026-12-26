from pathlib import Path
import json
import numpy as np
from PIL import Image
import yaml

from author_planet_cm_pots import BLENDED, FOOT, EXTRA, SMALL, TOPIARY, THIRD, state_name, SECOND, RSI, WORLD, bm
from author_planet_terrain_flora import GLB_STAGE
from planet_placed_glb_check import placed_meshes


def compare(path, n):
    roots, trace = placed_meshes(path, standalone=True)
    y, x = np.mgrid[-16:34, -4:36]
    rays = np.column_stack(((x.ravel()+.5-16)/32, ((FOOT | EXTRA | SMALL | TOPIARY | BLENDED)[n]-y.ravel()-.5)/32))
    height, paint = trace(roots[None], rays, front=True, highest=True, srgb_factors=True)
    src = Image.open(bm.resource_file(RSI) / (state_name(n) + ".png")).convert("RGBA")
    ref = np.asarray(src.crop((-4,-16,36,34))).reshape(-1,4)
    ink = ref[:,3] > 0
    mask = np.isfinite(height)
    alpha_errors = 0
    if n in BLENDED:
        # Avoid triangle diagonals and accumulate both faces to catch excess blending.
        fragments = []
        trace(roots[None], rays + [.003, .007], front=True, highest=True, fragments=fragments)
        transmission = np.ones(len(rays))
        for hits, _, alpha in fragments:
            np.multiply.at(transmission, hits, 1 - alpha)
        alpha_errors = int(np.count_nonzero(np.rint((1-transmission)*255) != ref[:, 3]))
    return [int(p.sum()) for p in (ink, ink & ~mask, ~ink & mask, ink & mask & (ref != paint).any(axis=1))] + [alpha_errors]


if __name__ == "__main__":
    for n in FOOT | EXTRA | SMALL | TOPIARY | BLENDED:
        name = f"CMU3DPottedPlant{n}.glb"
        result = compare(GLB_STAGE / name, n)
        print(name, "source/missing/excess/repainted/blendErrors", result)
        assert not any(result[1:])
