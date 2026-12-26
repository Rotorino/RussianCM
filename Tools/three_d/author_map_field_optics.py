"""Build dropped military and civilian field optics from their stock sprites."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from author_loose_tools import box
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from PIL import Image

MODEL = bm.WORLD_SOURCE / 'cmu_map_field_optics.yml'
BINOCULARS = '_RMC14/Objects/Devices/binoculars.rsi'
MONOCULAR = 'CMU14/Objects/Devices/monocular.rsi'
FAMILIES = [
    ('CMU3DMapFieldBinoculars', ['RMCBinoculars'], BINOCULARS,
     ['binoculars', 'd_binoculars', 's_binoculars', 'c_binoculars', 'u_binoculars']),
    ('CMU3DUtilityRMCBinocularsCivCloud', ['RMCBinocularsCiv','RMCBinocularsCivPVE'],
     BINOCULARS, ['binoculars_civ']),
    ('CMU3DMapFieldMonocular', ['RMCBinocularsPVE'], MONOCULAR, ['monocular'])]


def optics_parts(pool, state, pixels):
    y, x = np.indices((32, 32))
    if state == 'monocular':
        centers = [15.5]
        lens_y = 21.5
    elif state == 'binoculars_civ':
        centers = [11, 21]
        lens_y = 24.5
    else:
        centers = [12, 19]
        lens_y = 21
    distance = np.minimum.reduce([np.abs(x-center) for center in centers])
    field = np.ones((32, 32), dtype=int)
    field[distance <= 3] = 2
    field[distance <= 1.5] = 3
    lens = (distance <= 1.5) & (abs(y-lens_y) <= (1 if state == 'binoculars_civ' else 1.5))
    field[lens] = 4
    name = state.title().replace('_','')
    glazing = (pixels[:,:,3] > 0) & (pixels[:,:,3] < 255)
    body = pixels.copy()
    body[glazing] = 0
    parts = cable_relief(pool, name, body, field,
                         [('Housing and bridge', .096), ('Barrel flank', .139),
                          ('Barrel crown', .172), ('Objective lens', .159)])
    # The RSI leaves the edges of the objective glass translucent over the ground.
    glass = pixels.copy()
    glass[~glazing] = 0
    image = Image.fromarray(glass)
    if rect := image.getbbox():
        parts.append(box('Objective glazing', rect, .158, .159, '#FFFFFF', pool.crop(name+'Glass', image, rect)))
    verify_top_projection(pool, parts, pixels, state)
    return parts


def models(pool):
    source = Sources()
    for model_id, refs, rsi, states in FAMILIES:
        poses = {}
        for state in states:
            pixels = np.asarray(source.frame(rsi, state))
            parts = optics_parts(pool, state, pixels)
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id=model_id, label=states[0].replace('_',' ').capitalize(),
                   status='draft', referencePrototype=refs[0], sourcePrototypes=refs, referenceRsi=rsi,
                   referenceState=states[0], sourceDirections=1, sourceSpriteOffset='0,0',
                   sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                   parts=poses[states[0]]['frames'][0]['parts'], spriteStates=poses,
                   description='Dropped optics with source lens and housing artwork. See SOURCES_MAP_FIELD_OPTICS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('FieldOptics', 48200, 48299, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_field_optics.py', entries, check)
