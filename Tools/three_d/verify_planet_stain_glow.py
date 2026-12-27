"""Check exported wall stains and decorative glows at original RSI pixel centers."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import build_models as bm
from placement import vector
from planet_placed_glb_check import placed_meshes


def reference(model):
    folder = bm.resource_file(model['referenceRsi'])
    size = json.loads((folder / 'meta.json').read_bytes())['size']
    width, height = size['x'], size['y']
    direction = model['referenceDirection']
    with Image.open(folder / (model['referenceState'] + '.png')) as sheet:
        x = direction % (sheet.width // width) * width
        y = direction // (sheet.width // width) * height
        return sheet.convert('RGBA').crop((x, y, x + width, y + height))


def compare(node, trace, source, offset=(0, 0), angle=0):
    width, height = source.size
    y, x = np.mgrid[:height, :width]
    rays = np.column_stack(((x.ravel() + .5 - width / 2) / 32 + offset[0],
                            (y.ravel() + .5 - height / 2) / 32 - offset[1]))
    c, s = np.cos(angle), np.sin(angle)
    rays = rays @ np.array([[c, -s], [s, c]])
    fragments = []
    heights, color = trace(node, rays, highest=True, fragments=fragments, srgb_factors=True)
    hits = {}
    for indices, depths, alphas in fragments:
        for index, depth, alpha in zip(indices, depths, alphas):
            # Do not blend both triangles along a shared diagonal.
            key = index, round(depth, 6)
            hits[key] = max(hits.get(key, 0), alpha)
    transmission = np.ones(len(rays))
    for (index, _), alpha in hits.items():
        transmission[index] *= 1 - alpha
    actual = np.rint(255 * (1 - transmission))
    ref = np.array(source).reshape(-1, 4)
    ink = ref[:, 3] > 0
    return dict(painted=int(ink.sum()), partial=int((ink & (ref[:, 3] < 255)).sum()),
                alpha=int((ref[:, 3] != actual).sum()), coverage=int((ink != (actual > 0)).sum()),
                color=int((ink & np.any(ref[:, :3] != color[:, :3], axis=1)).sum()),
                raised=int((ink & (heights > .1)).sum()))


def models():
    return [m for family in ('wall_stains', 'hunter_glows')
            for m in bm.load_models(bm.WORLD_SOURCE / f'planet_{family}.yml')]


def verify():
    tested = 0
    with TemporaryDirectory() as directory:
        for model in models():
            source = reference(model)
            offset = (0, 0)
            if model['parts'][0]['label'] == 'decorative glow':
                part, = model['parts']
                assert part.get('unshaded')
                offset = (np.array(vector(part['min'])) + vector(part['max']))[:2] / 2
            path = Path(directory) / (model['id'] + '.glb')
            path.write_bytes(bm.glb_bytes(model))
            roots, trace = placed_meshes(path, standalone=True)
            result = compare(roots[None], trace, source, offset)
            assert not any(result[k] for k in ('alpha', 'coverage', 'color')), (model['id'], result)
            tested += 1
    assert tested >= 20
    print(tested, 'stain and glow models matched their source frames')


if __name__ == '__main__':
    verify()
