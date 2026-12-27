"""Build the TSEPA locker from its inherited police case, door and lamp layers."""
import argparse

import build_models as bm
from author_map_engineering_locker import locker
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_tsepa_locker.yml'
RSI = '_RMC14/Structures/Storage/Lockers/police.rsi'


def tsepa_locker(pool):
    model = locker(pool, RSI, shelf_rows=(7,))
    # Keep the rear face fixed. Hybrisa saves a stool directly in front of
    # this locker, so the hinge needs room for the full-width leaf to swing.
    back = .45
    mounted_back = .436
    depth_scale = .39
    hinge = -.443
    mounted_hinge = mounted_back + (hinge - back) * depth_scale
    for state in model['spriteStates'].values():
        parts = []
        for original in state['frames'][0]['parts']:
            part = original.copy()
            for end in ('min', 'max'):
                x,y,z = original[end]
                if part['label'] == 'Open door':
                    depth = mounted_hinge + (y - hinge)
                else:
                    depth = mounted_back + (y - back) * depth_scale
                part[end] = [x,depth,z]
            parts.append(part)
        state['frames'][0]['parts'] = parts
    model['parts'] = model['spriteStates']['locked']['frames'][0]['parts']
    model.update(id='CMU3DMapTSEPALocker', label='TSEPA locker', sourcePrototypes=['RMCLockerTSEPA'],
                 referencePrototype='RMCLockerTSEPA', referenceRsi=RSI,
                 description='See SOURCES_MAP_TSEPA_LOCKER.md.')
    return model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('TSEPALocker', 49120, 49159, check)
    model = tsepa_locker(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_tsepa_locker.py', [model], check)
