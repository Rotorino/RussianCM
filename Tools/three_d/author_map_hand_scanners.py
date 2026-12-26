"""Reconstruct the world sprites of the HF2 and forensic hand scanners."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_hand_scanners.yml'
FAMILIES = (
    ('HF2', ['CMHealthAnalyzer', 'RMCIntelRetrieveHealthAnalyzer'],
     '_RMC14/Objects/Medical/health_analyzer.rsi', 'health', [1]),
    ('Forensic', ['ForensicScanner'], 'Objects/Devices/forensic_scanner.rsi', 'icon', [.8, .2, .2]),
)


def sections(name):
    y, x = np.indices((32, 32))
    field = np.ones((32, 32), dtype=int)
    if name == 'HF2':
        field[y < 15] = 2
        field[x >= 24] = 3
        field[(x >= 8) & (x <= 18) & (y >= 16) & (y <= 22)] = 4
        field[(x >= 9) & (x <= 17) & (y >= 17) & (y <= 21)] = 5
        return field, [('Casing', .115), ('Twin probes', .075), ('Side connector', .084),
                       ('Monitor bezel', .128), ('Vital signs display', .123)]
    field[x >= 21] = 2
    field[(x >= 7) & (x <= 19) & (y >= 11) & (y <= 21)] = 3
    field[(x >= 8) & (x <= 18) & (y >= 12) & (y <= 20)] = 4
    field[(x >= 22) & (x <= 25) & ((y == 15) | (y == 18))] = 5
    return field, [('Casing', .118), ('Side grip', .141), ('Display bezel', .13),
                   ('Scan display', .125), ('Grip controls', .15)]


def author(check):
    pool = FixtureSurfaces('HandScanners', 52250, 52349, check, reuse_crops=True)
    source = Sources()
    models = []
    for name, refs, rsi, state, delays in FAMILIES:
        field, relief = sections(name)
        frames = []
        for frame in range(len(delays)):
            pixels = np.asarray(source.frame(rsi, state, frame=frame))
            parts = cable_relief(pool, f'{name}Frame{frame}', pixels, field, relief)
            verify_top_projection(pool, parts, pixels, f'{name} frame {frame}')
            frames.append(dict(parts=parts))
        models.append(dict(type='cmu3DModel', id=f'CMU3DMap{name}HandScanner', label=f'{name} hand scanner',
                           status='draft', sourcePrototypes=refs, referencePrototype=refs[0], referenceRsi=rsi,
                           referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                           sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                           parts=frames[0]['parts'], spriteStates={state: dict(frames=frames, delays=delays)},
                           description='See SOURCES_MAP_HAND_SCANNERS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_hand_scanners.py', models, check)
    y, x = np.indices((32, 32))
    probes = np.column_stack((x.ravel()-15.5, y.ravel()-15.5))/32
    for model in models:
        path = FIXTURE_OUTPUT / (model['id'] + '.glb')
        state = model['referenceState']
        delays = model['spriteStates'][state]['delays']
        for frame, delay in enumerate(delays):
            roots, trace = placed_meshes(path, standalone=True,
                                        animation=state if len(delays)>1 else None,
                                        seconds=sum(delays[:frame]) + delay/2)
            _, ink = trace(roots[None], probes, highest=True, srgb_factors=True)
            expected = np.asarray(source.frame(model['referenceRsi'], state, frame=frame))
            actual = ink.reshape(expected.shape)
            painted = expected[:,:,3] > 0
            assert np.array_equal(actual[:,:,3], expected[:,:,3]), (model['id'], frame)
            assert np.array_equal(actual[painted], expected[painted]), (model['id'], frame)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
