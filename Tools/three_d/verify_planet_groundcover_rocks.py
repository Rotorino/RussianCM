"""Replay fractional groundcover and rock paint against the standalone GLB writer."""
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import build_models as bm
from author_planet_scenery import components, extent
from placement import vector
from planet_placed_glb_check import placed_meshes


def projections(model, doc, root, ref):
    height, width = ref.shape[:2]
    y, x = np.mgrid[:height, :width]
    x = (x.ravel() + .5 - width / 2) / 32
    if not model['referencePrototype'].startswith('RMCRock'):
        yield root, False, np.column_stack((x, (y.ravel() + .5 - height / 2) / 32)), ref
        return

    # Separate stones use their own vertical origin. A common front projection
    # can hide a rear stone behind an unrelated foreground stone.
    groups = components((u, v) for v, u in zip(*np.where(ref[:, :, 3] > 0)))
    for i, group in enumerate(groups, 1):
        prefix = f'mineral {i} '
        nodes = [k for k in root['children'] if doc['nodes'][k]['name'].startswith(prefix)]
        assert nodes, (model['id'], prefix)
        face = next(p for p in model['parts'] if p['label'] == prefix + 'face 0')
        x0, _, _, y1 = extent(group)
        shift = vector(face['min'])[0] - (x0 - width / 2) / 32
        rays = np.column_stack((x + shift, (y1 - y.ravel() - .5) * .65 / 32))
        expected = np.zeros_like(ref)
        for u, v in group:
            expected[v, u] = ref[v, u]
        yield {'children': nodes}, True, rays, expected


def verify(sources=None):
    if sources is None:
        sources = [bm.WORLD_SOURCE / f'planet_{family}.yml' for family in ('groundcover', 'minerals')]
    tested = partial = 0
    with TemporaryDirectory() as directory:
        for source in sources:
            for model in bm.load_models(source):
                name = model['id']
                image = bm.resource_file(model['referenceRsi']) / (model['referenceState'] + '.png')
                with Image.open(image) as src:
                    ref = np.array(src.convert('RGBA'))
                count = int(np.sum((ref[:, :, 3] > 0) & (ref[:, :, 3] < 255)))
                if not count:
                    continue
                tested += 1
                partial += count
                tint = np.array(list(bytes.fromhex(model.get('referenceTint', '#FFFFFF')[1:])[:3]), float)
                ref[:, :, :3] = np.rint(ref[:, :, :3] * tint / 255)
                path = Path(directory) / (name + '.glb')
                raw = bm.glb_bytes(model)
                path.write_bytes(raw)
                length, = struct.unpack_from('<I', raw, 12)
                doc = json.loads(raw[20:20 + length])
                roots, trace = placed_meshes(path, standalone=True)
                for root, front, rays, expected in projections(model, doc, roots[None], ref):
                    fragments = []
                    _, color = trace(root, rays, front=front, highest=True, fragments=fragments, srgb_factors=True)
                    hits = {}
                    for indices, depths, alphas in fragments:
                        for index, depth, alpha in zip(indices, depths, alphas):
                            # Shared triangle edges represent a single surface.
                            key = index, round(depth, 6)
                            hits[key] = max(alpha, hits.get(key, 0))
                    transmission = np.ones(len(rays))
                    for (index, _), alpha in hits.items():
                        transmission[index] *= 1 - alpha
                    rgba = expected.reshape(-1, 4)
                    ink = rgba[:, 3] > 0
                    np.testing.assert_array_equal(np.rint(255 * (1 - transmission)), rgba[:, 3], err_msg=name)
                    np.testing.assert_array_equal(color[ink, :3], rgba[ink, :3], err_msg=name)
    assert tested >= 43, tested
    print(tested, 'models matched, including', partial, 'translucent pixels')


if __name__ == '__main__':
    verify()
