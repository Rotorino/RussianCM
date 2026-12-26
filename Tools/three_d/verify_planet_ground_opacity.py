"""Check the source-facing composite of closed environmental props."""
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import build_models as bm
from planet_placed_glb_check import placed_meshes


def verify(source=bm.WORLD_SOURCE / 'planet_environment_props.yml'):
    counts = {'CMU3DPlanetRMCGlowshroom': 116, 'CMU3DPlanetRMCPlanterBox': 148,
              'CMU3DPlanetRMCSoilNet': 0}
    models = bm.load_models(source, scene_model_ids=set(counts))
    assert {m['id'] for m in models} == set(counts)
    y, x = np.mgrid[:32, :32]
    rays = np.column_stack(((x.ravel() - 15.5) / 32, (y.ravel() - 15.5) / 32))
    with TemporaryDirectory() as directory:
        for model in models:
            name = model['id']
            image = bm.resource_file(model['referenceRsi']) / (model['referenceState'] + '.png')
            with Image.open(image) as src:
                ref = np.asarray(src.convert('RGBA')).reshape(1024, 4)
            raw = bm.glb_bytes(model)
            path = Path(directory) / (name + '.glb')
            path.write_bytes(raw)
            length, = struct.unpack_from('<I', raw, 12)
            materials = json.loads(raw[20:20 + length])['materials']
            for material in materials:
                unlit = 'KHR_materials_unlit' in material.get('extensions', {})
                assert unlit == (name == 'CMU3DPlanetRMCGlowshroom'), name
                if material.get('alphaMode') == 'BLEND':
                    assert not material.get('doubleSided'), name
            roots, trace = placed_meshes(path, standalone=True)
            fragments = []
            _, color = trace(roots[None], rays, highest=True, fragments=fragments, srgb_factors=True)
            # A ray on a triangle seam can hit the same painted face twice.
            hits = {}
            for indices, depths, alphas in fragments:
                for index, depth, alpha in zip(indices, depths, alphas):
                    key = index, round(depth, 6)
                    hits[key] = max(alpha, hits.get(key, 0))
            transmission = np.ones(len(ref))
            for (index, _), alpha in hits.items():
                transmission[index] *= 1 - alpha
            painted = ref[:, 3] > 0
            assert np.sum(painted & (ref[:, 3] < 255)) == counts[name], name
            np.testing.assert_array_equal(np.rint(255 * (1 - transmission)), ref[:, 3], err_msg=name)
            np.testing.assert_array_equal(color[painted, :3], ref[painted, :3], err_msg=name)
            print(name, int(painted.sum()), 'painted samples matched')


if __name__ == '__main__':
    verify()
