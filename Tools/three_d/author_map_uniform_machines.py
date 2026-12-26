"""Build the static and powered uniform and equipment cabinets."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_uniform_machines.yml'
DIRECTORY = '_RMC14/Structures/Machines/VendingMachines/ColMarTech/'
CABINETS = (
    ('Clothing', 'clothing', True, ['ColMarTechCrewSyntheticColony']),
    ('Dress', 'dress', True, ['RMCAutomatedPersonalUniformCloset']),
    ('Experimental', 'experimental', True, ['WeYaExperimentalToolsVendor']),
    ('Clf', 'gear', False, ['AU14CLFEquipmentVendor']),
    ('Gear', 'gear', True, ['ColMarTechCrewSyntheticGear']),
    ('MedicalGear', 'medical_gear', True, ['AU14CLFphysicianvendor']),
)


def sections(family, image, switched_off):
    y, x = np.indices((32, 32))
    if family == 'experimental':
        return [('Equipment header', y < 11, -.353, .34), ('Base', y >= 24, -.351, .34),
                ('Housing', (x < 5) | (x > 25), -.34, .34),
                ('Inset frame', (y == 11) | (y == 23), -.31, .34),
                ('Panel', y > 11, -.23, .34)]
    clothing = family in ('clothing', 'dress')
    shelf = 10
    bright = np.asarray(image)[:, :, :3].max(axis=2) > 70
    return [('Header', y < 5, -.35, .34), ('Uprights', (x < 3) | (x >= 30), -.36, .34),
            ('Kick plate', y >= 28, -.335, .34),
            ('Shelf rail', (y == 5) | (y == shelf) | (y == shelf + 1) | (y == 27), -.35, .34),
            ('Upper shelf', y < shelf, -.24, .34),
            ('Divider', (x == 16) if clothing else (y == 18), -.306, .34),
            ('Uniforms' if clothing else 'Stock', bright & (not switched_off), -.235, .34),
            ('Recess', y >= 0, -.13, .34)]


def machines(pool):
    source = Sources()
    for key, family, layered, owners in CABINETS:
        rsi = DIRECTORY + family + '.rsi'
        states = {}
        for state in (('off', 'base') if layered else ('base',)):
            image = source.frame(rsi, state)
            if layered:
                image = Image.alpha_composite(source.frame(rsi, 'off'), image)
            parts = assembly(pool, image, key + state.title(), state, 0,
                             profiles=sections(family, image, state == 'off'), pixels_per_tile=19)
            states[state] = dict(frames=[dict(parts=parts)], delays=[1])
        prefix = 'CMU3DMapUniformRack' if layered else 'CMU3DMapWardrobe'
        yield dict(type='cmu3DModel', id=prefix + key, label=family.replace('_', ' ') + ' cabinet',
                   status='draft', sourcePrototypes=owners, referencePrototype=owners[0], referenceRsi=rsi,
                   referenceState='base', sourceDirections=1, sourceSpriteOffset='0,0', useEntityRotation=True,
                   sourceSpriteRotates=True, parts=states['base']['frames'][0]['parts'], spriteStates=states,
                   description='See SOURCES_MAP_UNIFORM_MACHINES.md.')


def author(check):
    pool = FixtureSurfaces('UniformMachines', 52817, 53247, check, reuse_crops=True)
    entries = list(machines(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_uniform_machines.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
