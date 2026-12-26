"""Author the desk phone, its two cradle posts and the moving receiver."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_rotary_desk_phones.yml'
RSI = '_RMC14/Structures/rotary_phone.rsi'
BASE = 'rotary_phone'
PROTOTYPES = ['RMCRotaryPhone', 'RMCRotaryPhoneAdmin']


def phone_parts(pool, pixels, empty, name):
    y, x = np.indices(pixels.shape[:2])
    handset = (y < 15) & (pixels[:, :, 3] > 0) & np.any(pixels != empty, axis=2)
    body = pixels.copy()
    body[handset] = empty[handset]
    field = np.full(x.shape, 2)
    field[y >= 19] = 1
    field[(x >= 13) & (x <= 17) & (y >= 14) & (y <= 18)] = 3
    field[y <= 12] = 4
    parts = cable_relief(pool, name+'Body', body, field,
                         [('Front housing', .092), ('Sloping housing', .12),
                          ('Rotary dial', .14), ('Cradle posts', .168)])
    if handset.any():
        receiver = pixels.copy()
        receiver[~handset] = 0
        bridge = (x >= 13) & (x <= 17)
        receiver_parts = cable_relief(pool, name+'Receiver', receiver, np.where(bridge, 2, 1),
                                      [('Receiver cups', .185), ('Receiver bridge', .198)])
        for part in receiver_parts:
            if 'surface' not in part:
                part['min'][2] = .162 if part['label'] == 'Receiver bridge' else .119
        parts.extend(receiver_parts)
    verify_top_projection(pool, parts, pixels, name)
    return parts


def models(pool):
    source = Sources()
    empty = np.asarray(source.frame(RSI, BASE+'_ear'))
    states = {}
    for entry in source.metadata[RSI]['states']:
        state = entry['name']
        delays = entry.get('delays', [[1]])[0]
        frames = []
        for i in range(len(delays)):
            pixels = np.asarray(source.frame(RSI, state, frame=i))
            parts = phone_parts(pool, pixels, empty, state.replace('_', '').title()+str(i))
            frames.append(dict(parts=parts))
        states[state] = dict(frames=frames, delays=delays)
    yield dict(type='cmu3DModel', id='CMU3DRotaryPhone', label='Red rotary telephone', status='draft',
               referencePrototype=PROTOTYPES[0], sourcePrototypes=PROTOTYPES, referenceRsi=RSI,
               referenceState=BASE, sourceDirections=1, sourceSpriteOffset='0,0',
               sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
               parts=states[BASE]['frames'][0]['parts'], spriteStates=states,
               description='Desk phone with cradle, dial, status lamp and moving receiver. See SOURCES_MAP_ROTARY_DESK_PHONES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('RotaryDeskPhones', 48100, 48199, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_rotary_desk_phones.py', entries, check)
