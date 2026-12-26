"""Build the unfolded portable surgical bed with its stock buckle layer visible."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_loose_tools import box
from author_redux_coverage import Sources
from inventory import load_yaml
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief
from planet_placed_glb_check import placed_meshes

RSI = '_RMC14/Structures/Furniture/rollerbeds.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_occupied_surgical_bed.yml'


def stock_frame():
    sources = Sources()
    down = sources.frame(RSI, 'surgical_down')
    up = sources.frame(RSI, 'surgical_up')
    return np.asarray(Image.alpha_composite(down, up))


def model(pool, frame):
    owners = load_yaml((bm.WORLD_SOURCE / 'garrison_machinery_extra_cloud.yml').read_bytes())
    bed = next(m for m in owners if m['id'] == 'CMU3DPortableSurgicalBedCloud')
    parts = [p for p in bed['parts'] if p['label'].startswith(('bed lower', 'small bed caster'))]
    opaque = frame.copy()
    opaque[opaque[:, :, 3] < 255] = 0
    y, x = np.indices((32, 32))
    field = np.ones((32, 32), dtype=int)
    for left, right, section in ((3, 11, 2), (13, 20, 5), (22, 29, 6)):
        field[(x >= left) & (x < right) & (y >= 9) & (y < 18)] = section
    field[(y >= 21) & (y < 28)] = 3
    field[y >= 28] = 4
    pads = ['left surgical pad', 'center surgical pad', 'right surgical pad']
    sections = [('perimeter rail', .325), (pads[0], .335),
                ('lower carriage', .218), ('caster assembly', .088), (pads[1], .335), (pads[2], .335)]
    underside = {'perimeter rail': .212, 'lower carriage': .085, 'caster assembly': 0,
                 **dict.fromkeys(pads, .214)}
    for part in cable_relief(pool, 'Occupied', opaque, field, sections):
        if part['label'] in underside:
            part['min'][2] = underside[part['label']]
        parts.append(part)
    # Two almost transparent stock layers overlap between the front wheels.
    # A box has two horizontal faces. Each contributes one alpha byte.
    faint = (frame[:, :, 3] > 0) & (frame[:, :, 3] < 255)
    expected = np.zeros_like(faint)
    expected[31, 5:27] = True
    assert np.array_equal(faint, expected) and np.all(frame[faint] == (255, 255, 255, 2))
    parts.append(box('faint strip between casters', (5, 31, 27, 32), .001, .002, '#FFFFFF01'))
    return dict(type='cmu3DModel', id='CMU3DMapOccupiedSurgicalBed', label='Occupied portable surgical bed',
                status='draft', sourcePrototypes=[], referencePrototype='CMPortableSurgicalBed',
                referenceRsi=RSI, referenceState='surgical_up', sourceDirections=1, placement='floor',
                parts=parts, supportSurfaces=[p + ' finish' for p in pads],
                description='Raised surgical bed with its buckle layer visible. See SOURCES_VEHICLE_INTERIORS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('OccupiedSurgicalBed', 52503, 53247, check)
    frame = stock_frame()
    entry = model(pool, frame)
    pool.finish()
    export_batch(MODEL, 'author_map_occupied_surgical_bed.py', [entry], check)
    roots, trace = placed_meshes(FIXTURE_OUTPUT / (entry['id'] + '.glb'), standalone=True)
    y, x = np.indices((32, 32))
    probes = np.column_stack(((x.ravel() + .5 - 16) / 32, (y.ravel() + .5 - 16) / 32))
    _, rgba = trace(roots[None], probes, highest=True)
    rgba = rgba.reshape(frame.shape)
    opaque = frame[:, :, 3] == 255
    assert np.array_equal(rgba[opaque], frame[opaque])
    assert np.array_equal(rgba[:, :, 3] > 0, frame[:, :, 3] > 0)
    faint = (frame[:, :, 3] > 0) & ~opaque
    fragments = []
    trace(roots[None], probes[faint.ravel()], highest=True, fragments=fragments)
    for ray in range(int(faint.sum())):
        faces = {round(float(z), 6): a for ids, depths, alphas in fragments
                 for i, z, a in zip(ids, depths, alphas) if i == ray}
        assert round(255 * (1 - np.prod([1-a for a in faces.values()]))) == 2
