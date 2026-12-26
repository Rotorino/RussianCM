"""Sample the original chasm corners and both moving root-lattice shadows."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import build_models as bm
from layout import corner_parts
from planet_placed_glb_check import placed_meshes


def frame(sheet, index):
    columns = sheet.width // 32
    x, y = index % columns * 32, index // columns * 32
    return sheet.crop((x, y, x + 32, y + 32))


def compare(path, source, label, **options):
    roots, trace = placed_meshes(path, standalone=True, **options)
    y, x = np.mgrid[:32, :32]
    rays = np.column_stack(((x.ravel() - 15.5) / 32, (y.ravel() - 15.5) / 32))
    fragments = []
    _, color = trace(roots[None], rays, highest=True, fragments=fragments, srgb_factors=True)
    # One ray on a triangle seam can report the same physical face twice.
    hits = {}
    for indices, depths, opacity in fragments:
        for k, z, a in zip(indices, depths, opacity):
            key = k, round(z, 6)
            hits[key] = max(hits.get(key, 0), a)
    transmission = np.ones(1024)
    for (k, _), a in hits.items():
        transmission[k] *= 1 - a
    ref = np.array(source).reshape(1024, 4)
    ink = ref[:, 3] > 0
    np.testing.assert_array_equal(np.rint(255 * (1 - transmission)), ref[:, 3], err_msg=label)
    np.testing.assert_array_equal(color[ink, :3], ref[ink, :3], err_msg=label)


def verify():
    with TemporaryDirectory() as directory:
        chasm, = bm.load_models(bm.WORLD_SOURCE / 'planet_outdoor_appearances.yml',
                                scene_model_ids={'CMU3DPlanetChasm'})
        folder = bm.resource_file(chasm['referenceRsi'])
        sheets = []
        for state in range(8):
            with Image.open(folder / f'chasm_{state}.png') as sheet:
                sheets.append(sheet.convert('RGBA'))
        path = Path(directory) / (chasm['id'] + '.glb')
        for mask in range(256):
            source = Image.new('RGBA', (32, 32))
            # Stock SE, NE, NW and SW layers use different RSI directions.
            for direction, flags in ((0, (4, 32, 2)), (2, (1, 16, 4)), (1, (8, 128, 1)), (3, (2, 64, 8))):
                state = sum(1 << i for i, flag in enumerate(flags) if mask & flag)
                source.alpha_composite(frame(sheets[state], direction))
            path.write_bytes(bm.glb_bytes({**chasm, 'parts': corner_parts(chasm, mask)}))
            compare(path, source, f'chasm mask {mask}')

        lattice, = bm.load_models(bm.WORLD_SOURCE / 'planet_hydro_lattice.yml',
                                  scene_model_ids={'CMU3DPlanetHydroponicsLattice'})
        folder = bm.resource_file(lattice['referenceRsi'])
        state = lattice['referenceState']
        meta = json.loads((folder / 'meta.json').read_bytes())
        delays = next(s for s in meta['states'] if s['name'] == state)['delays'][0]
        assert delays == lattice['spriteStates'][state]['delays'] == [.9, 1.3]
        path = Path(directory) / (lattice['id'] + '.glb')
        path.write_bytes(bm.glb_bytes(lattice))
        with Image.open(folder / (state + '.png')) as sheet:
            for seconds, i in ((0, 0), (.899, 0), (.901, 1), (2.199, 1), (2.201, 0)):
                compare(path, frame(sheet.convert('RGBA'), i), f'lattice at {seconds}',
                        animation=state, seconds=seconds)
    print('Matched all 256 chasm masks, both lattice frames and the loop return')


if __name__ == '__main__':
    verify()
