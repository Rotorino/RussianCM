"""CMU14: independent visible controls for binary atmosphere devices."""
import argparse
import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_binary_pumps.yml'
RSI = 'Structures/Piping/Atmospherics/pump.rsi'
FAMILIES = {
    'Pressure': (['GasPressurePump', 'CMUGasPressurePump'], ['', 'On']),
    'Volume': (['CMUGasVolumePump'], ['', 'On', 'Blocked']),
    'PassiveGate': (['CMUGasPassiveGate'], ['']),
    'ManualValve': (['GasValve', 'CMUGasValve'], ['', 'On']),
}


def control(pool, image, name, family, direction):
    pixels = np.asarray(image)
    y, x = np.indices((32, 32))
    along = (y, 31-y, x, 31-x)[direction]
    across = (x, 31-x, 31-y, y)[direction]
    field = np.ones((32, 32), dtype=int)
    sections = [('Cast housing', .206)]
    if family == 'ManualValve':
        # The grip turns while the central spindle remains on the pipe.
        field[(abs(x-15.5) > 4) | (abs(y-15.5) > 4)] = 2
        field[(x-15.5)**2 + (y-15.5)**2 <= 5] = 3
        sections += [('Valve handle', .244), ('Spindle', .28)]
    else:
        field[along >= 26] = 2
        field[(along < 22) & (abs(across-15.5) <= 1.5)] = 3
        sections += [('Flow arrow', .163), ('Sight glass', .229)]
        if family == 'PassiveGate':
            field[along < 12] = 4
            sections.append(('Gate wheel', .259))
        elif family == 'Pressure':
            field[(along < 20) & (along % 2 == 0)] = 4
            sections.append(('Cooling ribs', .247))
    parts = cable_relief(pool, name, pixels, field, sections)
    verify_top_projection(pool, parts, pixels, name)
    return parts


def author(check):
    pool = FixtureSurfaces('BinaryPumps', 49798, 53247, check, reuse_crops=True)
    source = Sources()
    models = []
    for family, (refs, suffixes) in FAMILIES.items():
        root = 'pump' + family
        ids = ['CMU3DMapBinary' + family + d for d in ('South','North','East','West')]
        for i, name in enumerate(ids):
            states = {}
            for suffix in suffixes:
                state = root + suffix
                source.frame(RSI, state, i)
                meta = next(s for s in source.metadata[RSI]['states'] if s['name'] == state)
                delays = meta.get('delays', [[1]] * 4)[i]
                frames = [dict(parts=control(pool, source.frame(RSI, state, i, j),
                                             name + suffix + str(j), family, i)) for j in range(len(delays))]
                states[state] = dict(delays=delays, frames=frames)
            models.append(dict(type='cmu3DModel', id=name, label=family + ' control', status='draft',
                               sourcePrototypes=refs if i == 0 else [], referenceRsi=RSI, referenceState=root,
                               description='See SOURCES_MAP_BINARY_PUMPS.md for the independent pipe layer.',
                               referenceDirection=i, directionalModels=ids, yawOffset=RSI_YAW_OFFSET[i],
                               sourceDirections=4, sourceSpriteRotates=True, sourceSpriteOffset=[0,0],
                               parts=states[root]['frames'][0]['parts'], spriteStates=states))
    pool.finish()
    export_batch(MODEL, 'author_map_binary_pumps.py', models, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
