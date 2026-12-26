"""Check exported landing signs, ice shards, statues and fountain heads at original RSI pixel centers."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import build_models as bm
from placement import vector
from planet_placed_glb_check import placed_meshes


def reference(model, i, count):
    folder = bm.resource_file(model['referenceRsi'])
    size = json.loads((folder / 'meta.json').read_bytes())['size']
    width, height = size['x'], size['y']
    direction = model.get('referenceDirection', 0) * count + i
    with Image.open(folder / (model['referenceState'] + '.png')) as sheet:
        x = direction % (sheet.width // width) * width
        y = direction // (sheet.width // width) * height
        return sheet.convert('RGBA').crop((x, y, x + width, y + height))


def compare(node, trace, source, baseline, oblique):
    width, height = source.size
    y, x = np.mgrid[:height, :width]
    rays = np.column_stack(((x.ravel() + .5 - width / 2) / 32,
                            (y.ravel() + .5 - baseline) / 32))
    fragments = []
    heights, color = trace(node, rays, oblique=oblique, highest=True, fragments=fragments, srgb_factors=True)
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
    return [m for family in ('landing_signs', 'ice_shards', 'colossal_warriors', 'fountain_heads')
            for m in bm.load_models(bm.WORLD_SOURCE / f'planet_{family}.yml')]


def samples(model):
    state = model['referenceState']
    delays = model.get('spriteStates', {}).get(state, {}).get('delays') or [1.]
    for i in range(len(delays) + int(len(delays) > 1)):
        seconds = sum(delays[:i]) + (delays[i]/2 if i < len(delays) else .001)
        source = reference(model, i % len(delays), len(delays))
        name = model['id']
        ice = 'IceShard' in name
        if ice:
            baseline = 16
        elif 'Warrior' in name:
            baseline = 112
        elif 'Fountain' in name:
            baseline = 32 + 32 * (.018 if 'Flowing' in name else .055)
        else:
            baseline = 32 - round(vector(model['groundOffset'])[1]*32)
        yield dict(animation=state if len(delays)>1 else None, seconds=seconds), (source, baseline, not ice)


def verify():
    with TemporaryDirectory() as directory:
        path = Path(directory) / 'candidate.glb'
        for m in models():
            path.write_bytes(bm.glb_bytes(m))
            for args, reference_pose in samples(m):
                roots, trace = placed_meshes(path, standalone=True, **args)
                result = compare(roots[None], trace, *reference_pose)
                assert not any(result[k] for k in ('alpha','coverage','color')), (m['id'], result)


if __name__ == '__main__':
    verify()
