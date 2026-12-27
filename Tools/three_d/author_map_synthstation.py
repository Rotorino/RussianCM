"""Synthetic station shell, status animation and independent charge indicator."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_synthstation.yml'
OWNER = 'RMCSyntheticMaintenanceStation'
RSI = '_RMC14/Structures/Machines/synth_charger.rsi'
STATUS = ('borgcharger0', 'borgcharger1', 'borgcharger2')
CHARGE = ('statn_c0', 'statn_c20', 'statn_c60', 'statn_c80', 'statn_c100')


def author(check):
    pool = FixtureSurfaces('SynthStation', 36864, 53247, check, reuse_crops=True)
    src = Sources()
    src.frame(RSI, STATUS[0])
    timings = {s['name']: s.get('delays', [[1]])[0] for s in src.metadata[RSI]['states']}
    y, x = np.indices((32, 32))
    sections = [('Console', x >= 24, -.365, .345),
                ('Upper cowl', y < 7, -.33, .36),
                ('Side rail', (x < 9) | (x >= 20), -.395, .36),
                ('Step', y > 25, -.41, .36),
                ('Upper latch', y < 14, -.28, .36),
                ('Bay', y >= 14, -.12, .36)]
    shells = {}
    for state in STATUS:
        shells[state] = [assembly(pool, src.frame(RSI, state, 0, i), 'Shell'+state[-1]+str(i),
                                  state, 0, profiles=sections, pixels_per_tile=19)
                         for i in range(len(timings[state]))]
    lamps = {}
    for state in CHARGE:
        lamps[state] = []
        for i in range(len(timings[state])):
            image = src.frame(RSI, state, 0, i)
            l, t, r, b = rect = image.getbbox()
            surface = pool.crop('Charge'+state[7:]+'Frame'+str(i), image, rect)
            lamps[state].append(part('Charge indicator', [(l-16)/32, -.368, (32-b)/19],
                                     [(r-16)/32, -.367, (32-t)/19], '#FFFFFF', surface=surface,
                                     surfaceAxis='XZ', unshaded=True))
    poses = {}
    for state in STATUS:
        frames = [dict(parts=[*shell, lamps['statn_c100'][0]]) for shell in shells[state]]
        poses[state] = dict(frames=frames, delays=timings[state])
    for state in CHARGE:
        frames = [dict(parts=[*shells['borgcharger0'][0], lamp]) for lamp in lamps[state]]
        poses[state] = dict(frames=frames, delays=timings[state])
    model = dict(type='cmu3DModel', id='CMU3DMapSynthStation', label='Synthetic maintenance station',
                 status='draft', sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=RSI,
                 referenceState='borgcharger2', sourceDirections=1, sourceSpriteOffset='0,0',
                 parts=poses['borgcharger2']['frames'][0]['parts'], spriteStates=poses,
                 description='See SOURCES_MAP_SYNTHSTATION.md.')
    pool.finish()
    export_batch(MODEL, 'author_map_synthstation.py', [model], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
