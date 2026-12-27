"""Floor and wall substations with independently lit source panels."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_substations.yml'
RSI = 'Structures/Power/substation.rsi'
FLOOR = ['SubstationBasic', 'SubstationBasicEmpty']
WALL = 'SubstationWallBasic'


def unit(src, pool, direction=None):
    wall = direction is not None
    name = 'substation_wall' if wall else 'substation'
    state = 'screen_wall' if wall else 'screen'
    index = direction or 0
    labels = ['CMU3DMapSubstation'+face for face in ['South', 'North', 'East', 'West']]
    key = labels[index] if wall else 'CMU3DMapSubstationFloor'
    image = src.frame(RSI, name, index)
    bottom = image.getbbox()[3]
    y, x = np.indices((32, 32))
    scale = 32 if wall else 21
    lift = .98 if wall else 0
    if wall:
        profiles = [('Housing lip', (y < bottom-12) | (y >= bottom-2), -.628, -.48),
                    ('Control panel', y < bottom, -.607, -.48)]
    else:
        profiles = [('Insulators', y <= 5, -.063, .063),
                    ('Terminal cover', y <= 12, -.342, .34),
                    ('Feet', y >= 30, -.328, .328),
                    ('Lower grille', y >= 27, -.374, .35),
                    ('Vent', (x >= 16) & (x <= 27) & (y >= 15) & (y <= 25), -.353, .35),
                    ('Housing', y < 32, -.369, .35)]
    shell = assembly(pool, image, key, name, index, profiles=profiles, pixels_per_tile=scale)
    if wall:
        for box in shell:
            for endpoint in ('min', 'max'):
                box[endpoint][2] += lift
    timings = next(e for e in src.metadata[RSI]['states'] if e['name']==state)['delays'][index]
    frames = []
    for i in range(len(timings)):
        panels = shell.copy()
        for layer in ([state] if wall else [state, 'full']):
            frame = src.frame(RSI, layer, index, i if layer == state else 0)
            l, t, r, b = rect = frame.getbbox()
            ink = pool.crop(key+layer.replace('_','')+str(i), frame, rect)
            near = -.632 if wall else -.373
            panels.append(part(layer, [(l-16)/32, near, lift+(bottom-b)/scale],
                               [(r-16)/32, near+.001, lift+(bottom-t)/scale], '#FFFFFF',
                               surface=ink, surfaceAxis='XZ', unshaded=True))
        frames.append(dict(parts=panels))
    orientation = dict(directionalModels=labels, referenceDirection=index) if wall else {}
    owners = ([WALL] if index==0 else []) if wall else FLOOR
    return dict(type='cmu3DModel', id=key, label=name, status='draft', sourcePrototypes=owners,
                referencePrototype=WALL if wall else FLOOR[0], referenceRsi=RSI, referenceState=state,
                sourceDirections=4 if wall else 1, sourceSpriteOffset='0,0', sourceSpriteRotates=True,
                parts=frames[0]['parts'], spriteStates={state: dict(frames=frames, delays=timings)},
                description='See SOURCES_MAP_SUBSTATIONS.md.', **orientation)


def author(check):
    pool = FixtureSurfaces('Substations', 36864, 53247, check, reuse_crops=True)
    src = Sources()
    entries = [unit(src, pool, i) for i in (None, 0, 1, 2, 3)]
    pool.finish()
    export_batch(MODEL, 'author_map_substations.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
