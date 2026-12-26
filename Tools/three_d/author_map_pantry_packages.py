"""Build dropped oil, mayonnaise, cornmeal and rice packages from their stock world layers."""
import argparse

import numpy as np
import build_models as bm
from author_map_condiment_bottles import sections as bottle_sections
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch, FIXTURE_OUTPUT
from map_fixture_surfaces import FixtureSurfaces
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_pantry_packages.yml'
RSI = 'Objects/Consumable/Food/ingredients.rsi'
FAMILIES = [
    ('Mayo', 'Mayonnaise bottle', 'ReagentContainerMayo', 'mayo', 11),
    ('OliveOil', 'Olive oil bottle', 'ReagentContainerOliveoil', 'oliveoil', 10),
    ('Cornmeal', 'Cornmeal bag', 'ReagentContainerCornmeal', 'cornmeal-big', None),
    ('Rice', 'Rice bag', 'ReagentContainerRice', 'rice-big', None),
]


def bag_sections(image):
    alpha = np.asarray(image)[:,:,3] > 0
    y, x = np.indices(alpha.shape)
    # The folded upper seam, gussets and folded bottom narrow toward the edges.
    sides = np.zeros_like(alpha)
    for row, painted in enumerate(alpha):
        columns = np.flatnonzero(painted)
        if columns.size:
            sides[row] = (x[row] < columns[0]+2) | (x[row] > columns[-1]-2)
    return [('Paper lip', y < 10, -.045, .045), ('Folded shoulders', y < 12, -.075, .075),
            ('Side gussets', sides, -.085, .085), ('Bottom seam', y >= 22, -.09, .09),
            ('Filled pouch', alpha, -.12, .12)]


def author(check):
    source = Sources()
    pool = FixtureSurfaces('PantryPackages', 52350, 52599, check, reuse_crops=True)
    entries = []
    for name, label, prototype, base, cap in FAMILIES:
        states = {}
        for state in (base, base+'_open'):
            image = source.frame(RSI, state)
            profiles = bag_sections(image) if cap is None else bottle_sections(image, cap)
            prefix = name + ('Open' if state.endswith('_open') else 'Closed')
            parts = assembly(pool, image, prefix, state, 0, profiles=profiles, pixels_per_tile=32)
            states[state] = dict(frames=[dict(parts=parts)], delays=[1])
        entries.append(dict(type='cmu3DModel', id='CMU3DMapPantry'+name, label=label, status='draft',
                            sourcePrototypes=[prototype], referencePrototype=prototype, referenceRsi=RSI,
                            referenceState=base, sourceDirections=1, useEntityRotation=True,
                            sourceSpriteRotates=True, sourceSpriteOffset='0,0', placement='surface',
                            parts=states[base]['frames'][0]['parts'], spriteStates=states,
                            description='See SOURCES_MAP_PANTRY_PACKAGES.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_pantry_packages.py', entries, check)
    y,x = np.indices((32,32))
    for model in entries:
        for state in model['spriteStates']:
            image = source.frame(RSI, state)
            probes = np.column_stack((x.ravel()-15.5, image.getbbox()[3]-y.ravel()-.5))/32
            roots,trace = placed_meshes(FIXTURE_OUTPUT / (model['id']+'.glb'), standalone=True, scene_name=state)
            _,rgba = trace(roots[None], probes, front=True, srgb_factors=True)
            expected = np.asarray(image)
            actual = rgba.reshape(expected.shape)
            painted = expected[:,:,3] > 0
            assert np.array_equal(actual[:,:,3], expected[:,:,3]) and np.array_equal(actual[painted], expected[painted]), state


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
