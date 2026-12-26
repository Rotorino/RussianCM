"""Project all 256 IconSmooth neighborhoods from placed rock GLBs."""
from pathlib import Path
import argparse
from tempfile import gettempdir

from PIL import Image
import numpy as np

import build_models as bm
from author_planet_existing_rocks import FAMILIES
from export_scene import export_region
from layout import corner_parts
from planet_placed_glb_check import placed_meshes


def source(model, mask):
    name = model["id"].removeprefix("CMU3D")
    stem = FAMILIES[name][1]
    n, s, e, w, ne, se, sw, nw = [int(bool(mask & (1 << i))) for i in range(8)]
    image = Image.new("RGBA", (32, 32))
    for d, state in enumerate((e+2*se+4*s, w+2*nw+4*n, n+2*ne+4*e, s+2*sw+4*w)):
        sheet = Image.open(bm.resource_file(model["referenceRsi"]) / f"{stem}{state}.png").convert("RGBA")
        x, y = d % 2 * 32, d // 2 * 32
        image.alpha_composite(sheet.crop((x, y, x+32, y+32)))
    return np.asarray(image).reshape(-1, 4)


def check(out):
    out.mkdir(exist_ok=True, parents=True)
    library = bm.load_models(bm.WORLD_SOURCE, scene_model_ids={"CMU3D"+name for name in FAMILIES})
    assert len(library) == len(FAMILIES)
    y, x = np.mgrid[:32, :32]
    rays = np.column_stack(((x.ravel()-15.5)/32, (y.ravel()-15.5)/32))
    for model in library:
        mid = model["id"]
        entities = []
        variants = {}
        for mask in range(256):
            key = f"{mid}:corners:{mask}"
            variants[key] = corner_parts(model, mask)
            entities.append(dict(id=mask+1, prototype=model["sourcePrototypes"][0], modelId=mid,
                                 matchKind="exact", modelStatus=model["status"], yaw=0., renderYaw=0.,
                                 position=[mask % 16, mask // 16, 0], connectionMask=mask, geometryKey=key))
        scene = dict(map=dict(path=mid), instances=entities, geometryVariants=variants, tiles=[])
        for whole in (False, True):
            data, _ = export_region(scene, [model], [8, 8, 0], 24, False, False, whole_scene=whole)
            file = out / f"{mid}-{whole}.glb"
            file.write_bytes(data)
            roots, trace = placed_meshes(file)
            assert set(roots) == set(range(1, 257))
            for mask in range(256):
                node = roots[mask+1]
                assert node["extras"]["connectionMask"] == mask
                height, paint = trace(node, rays, highest=True, srgb_factors=True)
                assert np.allclose(height, FAMILIES[mid[5:]][2], atol=.00001)
                ref = source(model, mask)
                assert np.array_equal(ref, paint), (mid, mask, whole, int(np.any(ref != paint, axis=1).sum()))
            print(mid, whole, len(roots), "masks,", len(roots)*len(rays), "matched samples", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path(gettempdir()) / "cmu-planet-existing-rock-check")
    check(parser.parse_args().out)
