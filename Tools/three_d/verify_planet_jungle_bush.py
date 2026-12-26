"""Check front-view RGBA and transmitted light against original shrub frames."""
import numpy as np
from PIL import Image
import yaml

from author_planet_jungle_bush import WORLD, RSI
from author_planet_terrain_flora import GLB_STAGE
import build_models as bm
from planet_placed_glb_check import placed_meshes


def compare(node, trace, state):
    image = Image.open(bm.resource_file(RSI)/(state+".png")).convert("RGBA")
    y, x = np.mgrid[-2:66, -2:66]
    rays = np.column_stack(((x.ravel()+.5-32)/32, (image.getbbox()[3]-y.ravel()-.5)/32))
    ref = np.asarray(image.crop((-2, -2, 66, 66))).reshape(-1, 4)
    height, paint = trace(node, rays, front=True, highest=True, srgb_factors=True)

    # Offset the transmission sample within the same pixel to avoid triangle seams.
    fragments = []
    trace(node, rays+[.003, .007], front=True, highest=True, fragments=fragments)
    transmission = np.ones(len(rays))
    for hits, _, alpha in fragments:
        np.multiply.at(transmission, hits, 1-alpha)
    ink = ref[:, 3] > 0
    mask = np.isfinite(height)
    repainted = mask & ink & (ref != paint).any(axis=1)
    blend_errors = np.rint((1-transmission)*255) != ref[:, 3]
    return [int(a.sum()) for a in (ink, ink & ~mask, ~ink & mask, repainted, blend_errors)]


if __name__ == "__main__":
    for model in yaml.safe_load(WORLD.read_bytes()):
        if model.get("referenceRsi") != RSI:
            continue
        uid = model["id"]
        roots, trace = placed_meshes(GLB_STAGE/(uid+".glb"), standalone=True)
        result = compare(roots[None], trace, model["referenceState"])
        print(uid, "source/missing/excess/repainted/alpha", result)
        assert not any(result[1:])
