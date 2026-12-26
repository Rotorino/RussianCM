"""Author empty medical storage bags and the bundled thermal tarp."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch, FIXTURE_OUTPUT
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_medical_bags.yml'
RSI = '_RMC14/Objects/Medical/bodybags.rsi'
POSES = {
    'BodyBag': ('bodybag_closed', ['CMBodyBag', 'RMCBodyBagOpen']),
    'BodyBagFolded': ('bodybag_folded', ['CMBodyBagFolded']),
    'BodyBagOpen': ('bodybag_open', []),
    'ThermalTarpFolded': ('reactivetarp_folded', ['RMCThermalTarpV2Folded']),
}


def layers(source, state):
    image = source.frame(RSI, state)
    if state == 'bodybag_open':
        image = Image.alpha_composite(source.frame(RSI, 'bodybag_closed'), image)
    return np.asarray(image)


def relief(state):
    y, x = np.indices((32,32))
    if state == 'bodybag_folded':
        panel = np.where(x >= 21, 1, np.where((x <= 11) | (x >= 19), 2, 3))
        panel[(x < 21) & (y == 16)] = 4
        return panel, [('Tucked end', .071), ('Fold edge', .108), ('Folded fabric', .136), ('Tie', .144)]
    if state == 'reactivetarp_folded':
        panel = np.where((y < 14) | (y >= 21), 1, 2)
        panel[((x >= 9) & (x <= 12)) | ((x >= 17) & (x <= 19))] = 3
        panel[(y < 14) & (((x >= 10) & (x < 12)) | ((x >= 17) & (x < 19)))] = 4
        return panel, [('Rolled edges', .101), ('Tarp bundle', .154), ('Straps', .164), ('Clasps', .179)]
    edge = np.asarray([32,21,20,20,19,19,18,18,18,17,17,17,17,17,17,17,
                       17,17,17,17,17,17,17,18,18,19,19,20,21,22,23,23])
    if state == 'bodybag_open':
        panel = np.where(y >= edge[x], 1, 2)
        panel[(y < 13) | ((x >= 26) & (y < 21)) | (y >= 27)] = 3
        return panel, [('Front seam', .188), ('Liner', .072), ('Returned flap', .227)]
    panel = np.where((x < 4) | (x >= 28) | (y >= 24), 1, 2)
    panel[(x >= 9) & (x < 23) & (y == 14)] = 3
    return panel, [('Sewn perimeter', .119), ('Cover', .188), ('Zipper', .199)]


def author(check):
    source = Sources()
    pool = FixtureSurfaces('MedicalBags', 52803, 52869, check, reuse_crops=True)
    entries = []
    for name, (state, owners) in POSES.items():
        pixels = layers(source, state)
        parts = cable_relief(pool, name, pixels, *relief(state))
        verify_top_projection(pool, parts, pixels, state)
        entry = dict(type='cmu3DModel', id='CMU3DMap'+name, label=name, status='draft',
                     sourcePrototypes=owners, referencePrototype='CMBodyBag' if name.startswith('BodyBag') else owners[0],
                     referenceRsi=RSI, referenceState=state, sourceDirections=1, placement='surface',
                     useEntityRotation=True, parts=parts, folded=name.endswith('Folded'),
                     description='See SOURCES_MAP_MEDICAL_BAGS.md.')
        if name in ('BodyBag', 'BodyBagFolded'):
            entry['alternateFoldModel'] = 'CMU3DMapBodyBag' + ('Folded' if name == 'BodyBag' else '')
        entries.append(entry)
    pool.finish()
    export_batch(MODEL, 'author_map_medical_bags.py', entries, check)
    y,x = np.indices((32,32))
    probes = np.column_stack((x.ravel()-15.5,y.ravel()-15.5))/32
    for entry in entries:
        roots, trace = placed_meshes(FIXTURE_OUTPUT / (entry['id']+'.glb'), standalone=True)
        _, ink = trace(roots[None], probes, highest=True, srgb_factors=True)
        expected = layers(source, entry['referenceState']).reshape(-1,4)
        mask = expected[:,3] > 0
        assert np.array_equal(ink[:,3],expected[:,3]) and np.array_equal(ink[mask],expected[mask])
        print(entry['id'],int(mask.sum()),'painted samples matched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
