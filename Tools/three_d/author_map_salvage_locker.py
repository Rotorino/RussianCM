"""Build the salvage locker's case, hinged leaf and original lock indicators."""
import argparse
import math

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_salvage_locker.yml'
RSI = 'Structures/Storage/closet.rsi'
FAMILY = ['LockerSalvageSpecialist', 'LockerSalvageSpecialistFilledHardsuit']


def locker(pool):
    source = Sources()
    y, x = np.indices((32, 32))
    body = assembly(pool, source.frame(RSI, 'mining'), 'Mining', 'mining', 0, pixels_per_tile=18,
                    profiles=[('Folded case header', y < 8, -.16, .37),
                              ('Side walls', (x <= 10) | (x >= 21), -.16, .37),
                              ('Bottom sill', y == 30, -.16, .37),
                              ('Cabinet back', y >= 0, .34, .37)])
    door = source.frame(RSI, 'mining_door')
    closed = body + assembly(pool, door, 'Closed', 'mining_door', 0, pixels_per_tile=18,
                             profiles=[('Steel door', y >= 0, -.185, -.16)])
    poses = {}
    for state in ('locked', 'unlocked'):
        lamp = source.frame(RSI, state)
        l, t, r, b = rect = lamp.getbbox()
        face = pool.crop(state.title()+'Lamp', lamp, rect)
        parts = closed + [part('Lock indicator', [(l-16)/32, -.190, (31-b)/18],
                               [(r-16)/32, -.180, (31-t)/18], '#FFFFFF',
                               surface=face, surfaceAxis='XZ', unshaded=True)]
        poses[state] = dict(frames=[dict(parts=parts)], delays=[1])

    leaf = source.frame(RSI, 'mining_open')
    l, top, r, _ = leaf.getbbox()
    door_width = door.getbbox()[2] - door.getbbox()[0]
    cosine = (r-l)/door_width
    angle = math.acos(cosine)
    strip = 1/(32*cosine)
    opened = list(body)
    for col in range(l, r):
        _, t, _, b = leaf.crop((col, 0, col+1, 32)).getbbox()
        rect = (col, t, col+1, b)
        face = pool.crop(f'OpenDoor{col}', leaf, rect)
        cx = (col+.5-16)/32
        cy = -.1725 - (r-col-.5)*strip*math.sin(angle)
        high = (31-top)/18
        opened.append(part('Open door', [cx-strip/2, cy-.0125, high-(b-t)/18],
                           [cx+strip/2, cy+.0125, high], '#FFFFFF',
                           surface=face, surfaceAxis='XZ', yaw=math.degrees(angle)))
    poses['mining_open'] = dict(frames=[dict(parts=opened)], delays=[1])
    return dict(type='cmu3DModel', id='CMU3DMapSalvageLocker', label='Salvage equipment locker',
                status='draft', sourcePrototypes=FAMILY, referencePrototype=FAMILY[0],
                referenceRsi=RSI, referenceState='locked', sourceDirections=1, sourceSpriteOffset='0,0',
                parts=poses['locked']['frames'][0]['parts'], spriteStates=poses,
                description='Salvage storage cabinet with hinged door and lock indicators. See SOURCES_MAP_SALVAGE_LOCKER.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('SalvageLocker', 45650, 45699, check)
    entry = locker(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_salvage_locker.py', [entry], check)
