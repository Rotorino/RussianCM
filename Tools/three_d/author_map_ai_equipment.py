"""AI machinery bays, laboratory sensor cabinet and four-view desk consoles."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly, DIRECTIONS
from author_redux_coverage import Sources
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces
from telecom_states import AI_RSI, AI_CABINETS


MODEL = bm.WORLD_SOURCE / 'cmu_map_ai_equipment.yml'
OWNERS = {
    'Processor': ['RMCAICoreProcessor', 'MUTHURAICoreProcessor'],
    'Bioscan': ['RMCAICoreProcessorBioscan', 'RMCAICoreProcessorInterface'],
    'Hermes': ['RMCAICoreProcessorHERMES'],
    'Substrate': ['RMCAICoreSubstrate', 'AU14AICoreSubstrateMUTHUR'],
    'CPU': ['RMCAICoreCPU', 'AU14AICoreCPUMUTHUR'],
    'WhiteSensor': ['RMCWhiteSensorComputer'],
}
DESKS = ['RMCAIConsoleHERMES', 'RMCAIConsoleARES']


def profiles(name, direction=0):
    y, x = np.indices((32, 32))
    if name == 'Console':
        if direction >= 2:
            side = x if direction == 2 else 31 - x
            return [('Foot', y >= 21, -.248, .238), ('Keyboard', (side >= 20) & (y >= 16), -.235, .235),
                    ('Side bezel', side >= 15, -.209, .209), ('Display housing', y < 17, -.177, .177),
                    ('Housing base', y >= 17, -.192, .192)]
        if direction == 1:
            return [('Rear base', y >= 15, -.233, .248), ('Rim', (x < 10) | (x >= 22), -.218, .17),
                    ('Rear shell', y < 15, -.19, .194)]
        return [('Base', y >= 21, -.254, .225), ('Keypad', y >= 16, -.244, .187),
                ('Bezel', (x <= 10) | (x >= 21) | (y < 6) | (y >= 13), -.085, .22),
                ('Screen', y < 13, -.061, .194)]
    if name == 'WhiteSensor':
        return [('Hood', y < 7, -.306, .34), ('Side panels', (x < 2) | (x >= 30), -.316, .34),
                ('Display', (x >= 15) & (y <= 17), -.259, .34), ('Controls', y <= 17, -.29, .34),
                ('Desktop', y < 24, -.402, .34), ('Plinth', y >= 24, -.325, .34)]
    if name == 'Substrate':
        return [('Fan cowls', y < 4, -.242, .205), ('Frame', (x < 3) | (x >= 30), -.371, .342),
                ('Channels', (x <= 8) & (y <= 15), -.335, .342), ('Grilles', y < 16, -.308, .342),
                ('Access panel', y < 24, -.336, .342), ('Bus', y < 28, -.371, .342),
                ('Base', y >= 28, -.35, .342)]
    if name == 'CPU':
        return [('Housing', (x < 3) | (x >= 29) | (y < 4), -.35, .335),
                ('Core socket', y < 13, -.302, .335), ('Divider', y < 16, -.36, .335),
                ('Display', (x >= 17) & (y < 25), -.31, .335), ('Drives', y < 27, -.334, .335),
                ('Base', y >= 27, -.352, .335)]
    return [('Front rails', (x < 2) | (x == 16) | (x == 22) | (x > 29), -.359, .341),
            ('Main bank', (x < 17) & (y < 15), -.302, .341),
            ('Status spine', (x >= 17) & (x <= 21), -.262, .341),
            ('Side bank', (x >= 23) & (y < 20), -.322, .341), ('Foot', y >= 29, -.371, .341),
            ('Lower cover', y >= 15, -.342, .341)]


def models(pool):
    source = Sources()
    for key, owners in OWNERS.items():
        rsi, off, on = AI_CABINETS[key]
        base = source.frame(rsi, off)
        poses = {}
        for state in (off, on):
            metadata = next(s for s in source.metadata[rsi]['states'] if s['name'] == state)
            delays = metadata.get('delays', [[1]])[0]
            frames = []
            for index in range(len(delays)):
                image = base if state == off else Image.alpha_composite(base, source.frame(rsi, state, frame=index))
                label = key + ('Dark' if state == off else 'Lit') + str(index)
                parts = assembly(pool, image, label, state, 0, profiles=profiles(key), pixels_per_tile=19)
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames, delays=delays)
        yield dict(type='cmu3DModel', id='CMU3DMapAI' + key, label=key + ' cabinet', status='draft',
                   sourcePrototypes=owners, referencePrototype=owners[0], referenceRsi=rsi, referenceState=off,
                   sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                   parts=poses[off]['frames'][0]['parts'], spriteStates=poses,
                   description='See SOURCES_MAP_AI_EQUIPMENT.md.')
    ids = ['CMU3DMapAIDesk' + facing for facing in DIRECTIONS]
    for i, uid in enumerate(ids):
        image = source.frame(AI_RSI, 'console', i)
        parts = assembly(pool, image, 'Console' + DIRECTIONS[i], 'console', i,
                         profiles=profiles('Console', i), pixels_per_tile=32)
        yield dict(type='cmu3DModel', id=uid, label='AI console ' + DIRECTIONS[i], status='draft',
                   sourcePrototypes=DESKS if i == 0 else [], referencePrototype=DESKS[0],
                   referenceRsi=AI_RSI, referenceState='console', referenceDirection=i, sourceDirections=4,
                   sourceSpriteRotates=True, useEntityRotation=True, sourceSpriteOffset='0,0', placement='surface',
                   backWallMountTargets=['CMWallMetalAlmayer', 'CMWallReinforcedHeavyAlmayerAI'],
                   directionalModels=ids, yawOffset=RSI_YAW_OFFSET[i], parts=parts,
                   spriteStates={'console':dict(frames=[dict(parts=parts)], delays=[1])},
                   description='See SOURCES_MAP_AI_EQUIPMENT.md.')


def author(check):
    pool = FixtureSurfaces('AIEquipment', 49721, 50499, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_ai_equipment.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
