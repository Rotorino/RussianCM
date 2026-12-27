"""Check solid projections and the alpha of exposed ground shadows."""
import numpy as np
from PIL import Image
import yaml

from author_planet_natural_props import STATES, WORLD, bm
from author_planet_terrain_flora import GLB_STAGE
from planet_placed_glb_check import placed_meshes


def compare(node, trace, model):
    state = model["referenceState"]
    source = bm.resource_file(model["referenceRsi"])
    image = Image.open(source/(state+".png")).convert("RGBA")
    size = image.width
    y, x = np.mgrid[-2:size+2, -2:size+2]
    x, y = (x.ravel()+.5-size/2)/32, y.ravel()+.5
    ref = np.asarray(image.crop((-2, -2, size+2, size+2))).reshape(-1, 4)
    solid = ref[:, 3] == 255
    shadow = (ref[:, 3] > 0) & ~solid
    front = state != "rock06"
    bottom = image.getchannel("A").point(lambda a: 255 if a == 255 else 0).getbbox()[3]
    offset = .7 if state == "treestump" else 0
    top = np.column_stack((x, (y-size/2)/32-offset))
    rays = np.column_stack((x, (bottom-y)/32)) if front else top
    height, paint = trace(node, rays, front=front, highest=True, srgb_factors=True)
    actual = np.isfinite(height) if front else height > .011
    fragments = []
    z, ground = trace(node, top+[.002, .003], highest=True, fragments=fragments, srgb_factors=True)
    transmission = np.ones(len(top))
    for hits, _, alpha in fragments:
        np.multiply.at(transmission, hits, 1-alpha)
    exposed = z < .011
    expected = np.where(shadow, ref[:, 3], 0)
    errors = exposed & (np.rint((1-transmission)*255) != expected)
    errors |= exposed & shadow & (ground[:, :3] != ref[:, :3]).any(axis=1)
    return [int(mask.sum()) for mask in (solid, solid & ~actual, actual & ~solid,
                                        solid & actual & (paint != ref).any(axis=1), errors, shadow & exposed)]


if __name__ == "__main__":
    for model in yaml.safe_load(WORLD.read_bytes()):
        if model.get("referencePrototype") not in STATES:
            continue
        roots, trace = placed_meshes(GLB_STAGE/(model["id"]+".glb"), standalone=True)
        stats = compare(roots[None], trace, model)
        print(model["id"], "solid/missing/excess/repainted/alpha/exposed", stats)
        assert not any(stats[1:5]) and stats[5]
