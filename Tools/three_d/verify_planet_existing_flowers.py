"""Check top-view RGBA and transmitted light against original flower frames."""
import numpy as np
from PIL import Image
import yaml

from author_planet_existing_flowers import ART, FILES, RSI
from author_planet_terrain_flora import GLB_STAGE
import build_models as bm
from planet_placed_glb_check import placed_meshes


def compare(node, trace, state):
    image = Image.open(bm.resource_file(RSI)/(state+".png")).convert("RGBA")
    return compare_image(node, trace, image)


def compare_image(node, trace, image):
    y, x = np.mgrid[-2:34, -2:34]
    rays = np.column_stack(((x.ravel()+.5-16)/32, (y.ravel()+.5-16)/32))
    ref = np.asarray(image.crop((-2, -2, 34, 34))).reshape(-1, 4)
    height, paint = trace(node, rays, highest=True, srgb_factors=True)

    # Offset the transmission sample within the same pixel to avoid triangle seams.
    fragments = []
    trace(node, rays+[.003, .007], highest=True, fragments=fragments)
    transmission = np.ones(len(rays))
    for hits, _, alpha in fragments:
        np.multiply.at(transmission, hits, 1-alpha)
    ink = ref[:, 3] > 0
    mask = np.isfinite(height)
    # Texture alpha may live in the material factor. Test combined alpha below.
    repainted = mask & ink & (ref[:, :3] != paint[:, :3]).any(axis=1)
    blend_errors = np.rint((1-transmission)*255) != ref[:, 3]
    return [int(a.sum()) for a in (ink, ink & ~mask, ~ink & mask, repainted, blend_errors)]


if __name__ == "__main__":
    for model in [m for f in FILES for m in yaml.safe_load(ART.with_name(f).read_bytes())]:
        if model.get("referenceRsi") != RSI:
            continue
        uid = model["id"]
        roots, trace = placed_meshes(GLB_STAGE/(uid+".glb"), standalone=True)
        result = compare(roots[None], trace, model["referenceState"])
        print(uid, "source/missing/excess/repainted/alpha", result)
        assert not any(result[1:])
