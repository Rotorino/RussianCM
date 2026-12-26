"""Compare unlit source paint and transmitted alpha on intact upright vegetation."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import build_models as bm
from placement import vector
from planet_placed_glb_check import placed_meshes


def poses(model):
    folder = bm.resource_file(model['referenceRsi'])
    size = json.loads((folder / 'meta.json').read_bytes())['size']
    w, h = size['x'], size['y']
    default = {model['referenceState']: {'frames': [{'parts': model['parts']}]}}
    for state, spec in model.get('spriteStates', default).items():
        with Image.open(folder / (state + '.png')) as image:
            sheet = image.convert('RGBA')
        for i, frame in enumerate(spec['frames']):
            x, y = i % (sheet.width // w) * w, i // (sheet.width // w) * h
            src = sheet.crop((x, y, x + w, y + h))
            left, _, _, bottom = src.getbbox()
            # Fitted blue vase petals use solid runs, so the outermost
            # source column may be wider than the textured vessel.
            fitted = model['id'] == 'CMU3DPlanetBlueVaseOverHorizonFlower'
            origin = min(vector(p['min'])[0] for p in frame['parts'] if fitted or p.get('surface'))
            yy, xx = np.mgrid[:h, :w]
            rays = np.column_stack(((xx.ravel() + .5 - left) / 32 + origin, (bottom - yy.ravel() - .5) / 32))
            options = {}
            if len(spec['frames']) > 1:
                time = sum(spec['delays'][:i]) + spec['delays'][i] / 2
                options.update(animation=state, seconds=time)
            elif 'spriteStates' in model:
                options.update(scene_name=state)
            yield state, i, options, rays, np.array(src).reshape(-1, 4)


def check_pose(path, rays, ref, options, label):
    roots, trace = placed_meshes(path, standalone=True, **options)
    fragments = []
    _, color = trace(roots[None], rays, front=True, highest=True, fragments=fragments, srgb_factors=True)
    hits = {}
    for indices, depths, alphas in fragments:
        for k, depth, alpha in zip(indices, depths, alphas):
            # Count a shared triangle edge once at each physical depth.
            key = k, round(depth, 6)
            hits[key] = max(alpha, hits.get(key, 0))
    transmission = np.ones(len(rays))
    for (k, _), alpha in hits.items():
        transmission[k] *= 1 - alpha
    ink = ref[:, 3] > 0
    np.testing.assert_array_equal(np.rint(255 * (1 - transmission)), ref[:, 3], err_msg=label)
    np.testing.assert_array_equal(color[ink, :3], ref[ink, :3], err_msg=label)


def verify():
    models = []
    for family in ('trees', 'shrubs', 'specimens', 'vases'):
        models.extend(bm.load_models(bm.WORLD_SOURCE / f'planet_{family}.yml'))
    models.extend(bm.load_models(bm.WORLD_SOURCE / 'planet_flower_arrangements.yml',
                                 scene_model_ids={'CMU3DPlanetBlueVaseOverHorizonFlower'}))
    tested = partial = 0
    with TemporaryDirectory() as directory:
        for model in models:
            path = Path(directory) / (model['id'] + '.glb')
            path.write_bytes(bm.glb_bytes(model))
            for state, i, options, rays, ref in poses(model):
                check_pose(path, rays, ref, options, f'{path.stem} {state} frame {i}')
                partial += int(np.sum((ref[:, 3] > 0) & (ref[:, 3] < 255)))
                tested += 1
    assert len(models) >= 68 and tested >= 71 and partial >= 17352
    print(len(models), 'models,', tested, 'poses and', partial, 'translucent pixels matched')


if __name__ == '__main__':
    verify()
