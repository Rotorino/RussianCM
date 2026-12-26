"""Build the cash hot-food vendor's cabinet and illuminated bowl from its original RSI."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_cash_snack_vendor.yml'
ID = 'CMU3DMapCashSnackVendor'
PROTOTYPE = 'AU14CashVendorSnackMachine'
BAY_WALLS = ['RMCWallHybrisa', 'RMCWallHybrisaEngi', 'RMCWallHybrisaEngiReinforced',
             'RMCWallHybrisaReinforced', 'RMCWallHybrisaResearchReinforced']
RSI = '_RMC14/Structures/Machines/VendingMachines/snack.rsi'


def model(pool):
    source = Sources()
    shell = source.frame(RSI, 'off')
    lamps = source.frame(RSI, 'normal-unshaded')
    y, x = np.indices((32, 32))
    illuminated = np.asarray(lamps)[:, :, 3] != 0
    regions = [
        ('Silver rails', (x < 8) | (x > 24), -.322, .15),
        ('Header', y < 9, -.322, .15),
        ('Upper control bank', (y < 16) & (x >= 9) & (x < 24), -.337, .15),
        ('Delivery recess', (x >= 12) & (x <= 20) & (y >= 26) & (y <= 27), -.19, .15),
        ('Pickup rim', (x >= 11) & (x <= 21) & (y >= 24) & (y <= 27), -.332, .15),
        ('Bottom plinth', y >= 29, -.324, .15),
        ('Emblem panel', y >= 0, -.331, .15),
    ]
    poses = {}
    for state in ('off', 'normal-unshaded'):
        powered = state == 'normal-unshaded'
        image = Image.alpha_composite(shell, lamps) if powered else shell
        profiles = [(name + suffix, mask & subset, near, far) for name, mask, near, far in regions
                    for suffix, subset in ([(' lamp', illuminated), ('', ~illuminated)] if powered else [('', True)])]
        parts = assembly(pool, image, 'Powered' if powered else 'Off', state, 0,
                         profiles=profiles, pixels_per_tile=1/.038)
        for part in parts:
            # The source fixture is half a tile wide. Scale the complete front
            # proportionally to fit it, keeping every printed pixel and lamp.
            for key in ('min','max'):
                x,y,z = part[key]
                part[key] = [x*.75,y,z*.75]
            if part['label'].endswith(' lamp face'):
                part['unshaded'] = True
        poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
    return dict(type='cmu3DModel', id=ID, label='WY Hot Foods cash vendor', status='draft',
                sourcePrototypes=[PROTOTYPE], referencePrototype=PROTOTYPE, referenceRsi=RSI,
                referenceState='normal-unshaded', sourceDirections=1, sourceSpriteOffset='0,0',
                faceAwayFromWall=True, faceAwayFromWindows=True, backWallMountTargets=BAY_WALLS,
                parts=poses['normal-unshaded']['frames'][0]['parts'], spriteStates=poses,
                description='Cabinet, indicator lights and illuminated bowl. See SOURCES_MAP_CASH_SNACK_VENDOR.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('CashSnackVendor', 45550, 45599, check)
    entry = model(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_cash_snack_vendor.py', [entry], check)
