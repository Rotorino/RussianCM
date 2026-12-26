"""Four directional views of stock SS14 computer cabinets and powered interfaces."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly, DIRECTIONS
from author_redux_coverage import Sources
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces
from workstation_states import RSI, WORKSTATIONS

MODEL = bm.WORLD_SOURCE / 'cmu_map_workstations.yml'


def profiles(direction, screen, keys):
    y, x = np.indices((32, 32))
    if direction in (2, 3):
        side = x if direction == 2 else 31-x
        return [('Display', screen, -.221, .232), ('Key lights', keys, -.288, .25),
                ('Keyboard', side >= 19, -.287, .25), ('Bezel', side >= 13, -.224, .232),
                ('Rack', y < 19, -.195, .21), ('Stand', y >= 19, -.215, .244)]
    if direction == 1:
        return [('Display', screen, -.175, .29), ('Key lights', keys, -.194, .32),
                ('Key tray', y < 12, -.193, .32), ('Shoulder', y < 18, -.174, .29),
                ('Cabinet', y < 27, -.275, .242), ('Base', y >= 27, -.27, .254)]
    return [('Display', screen, -.232, .268), ('Key lights', keys, -.346, .255),
            ('Keyboard', (y >= 17) & (y < 26), -.345, .255),
            ('Display glass', (x >= 5) & (x < 27) & (y >= 6) & (y < 17), -.231, .268),
            ('Housing', y < 17, -.267, .268), ('Base', y >= 26, -.304, .236)]


def models(pool):
    src = Sources()
    for (screen, keys), owners in WORKSTATIONS.items():
        stem = ''.join(s.capitalize() for s in screen.replace('-', '_').split('_'))
        ids = ['CMU3DMapWorkstation' + stem + face for face in DIRECTIONS]
        for i, uid in enumerate(ids):
            case = Image.alpha_composite(src.frame(RSI, 'computer', i), src.frame(RSI, 'generic_keyboard', i))
            cap = src.frame(RSI, keys, i)
            poses = {}
            for state in ('computer', screen):
                meta = next(s for s in src.metadata[RSI]['states'] if s['name'] == state)
                delays = meta.get('delays', [[1]]*4)[i]
                frames = []
                for k in range(len(delays)):
                    lit = state != 'computer'
                    display = src.frame(RSI, screen, i, k) if lit else Image.new('RGBA', (32, 32))
                    image = Image.alpha_composite(Image.alpha_composite(case, display), cap)
                    markings = np.asarray(cap)[:, :, 3] > 0
                    graphics = (np.asarray(display)[:, :, 3] > 0) & ~markings
                    label = stem + DIRECTIONS[i] + ('On' if lit else 'Off') + str(k)
                    parts = assembly(pool, image, label, state, i, profiles=profiles(i, graphics, markings))
                    for part in parts:
                        if lit and part['label'] in ('Display face', 'Key lights face'):
                            part['unshaded'] = True
                    frames.append(dict(parts=parts))
                poses[state] = dict(frames=frames, delays=delays)
            yield dict(type='cmu3DModel', id=uid, label=stem + ' workstation ' + DIRECTIONS[i], status='draft',
                       sourcePrototypes=owners if not i else [], referencePrototype=owners[0],
                       referenceRsi=RSI, referenceState=screen, referenceDirection=i, sourceDirections=4,
                       sourceSpriteRotates=True, useEntityRotation=True, sourceSpriteOffset='0,0',
                       directionalModels=ids, yawOffset=RSI_YAW_OFFSET[i],
                       parts=poses[screen]['frames'][0]['parts'], spriteStates=poses,
                       description='See SOURCES_MAP_WORKSTATIONS.md.')


def author(check):
    pool = FixtureSurfaces('Workstations', 49798, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_workstations.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
