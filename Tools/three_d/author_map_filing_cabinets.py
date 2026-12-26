"""Build the steel filing cabinet and wooden drawer cabinets from their storage layers."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_filing_cabinets.yml'
RSI = '_RMC14/Structures/Storage/filing_cabinet.rsi'
FAMILIES = (
    ('CMFilingCabinet', 'CMU3DFilingCabinet', 'filingcabinet', 'Steel filing cabinet', 1.465),
    ('CMFilingCabinetTallWood', 'CMU3DMapTallWoodFilingCabinet', 'tallcabinetwood', 'Tall wooden filing cabinet', 1.75),
    ('CMFilingCabinetChestWood', 'CMU3DMapWoodFilingChest', 'chestdrawerwood', 'Wooden filing chest', 1.05),
)


def models(pool):
    source = Sources()
    y, x = np.indices((32, 32))
    for proto, model_id, base, label, height in FAMILIES:
        closed = source.frame(RSI, base)
        left, top, right, bottom = closed.getbbox()
        steel = base == 'filingcabinet'
        poses = {}
        for opened in (False, True):
            state = base + ('-open' if opened else '')
            face = source.frame(RSI, state)
            assert Image.alpha_composite(closed, face).tobytes() == face.tobytes()
            profiles = [('top cap', y == top, -.27, .29),
                        ('Cabinet top', y < (13 if steel else top + 7), -.25, .28),
                        ('Side stile', (x == left) | (x == right - 1), -.25, .28)]
            if opened:
                profiles.extend([('Open drawer well', (y >= 18) & (y < 22), -.145, .26),
                                 ('Extended drawer pull', (y == (26 if steel else 24)) & (x >= 14) & (x < 18), -.445, .25),
                                 ('Extended drawer front', (y >= 22) & (y < 28), -.415, .25)])
            pulls = (17, 23, 29) if steel else (14, 21, 27)
            if opened:
                pulls = (17, 26, 29) if steel else (14, 24, 28)
            profiles.extend([('Drawer pull', np.isin(y, pulls) & (x >= 14) & (x < 18), -.31, .25),
                             ('Bottom plinth', y >= 30, -.25, .27),
                             ('Drawer face', y >= top, -.275, .27)])
            parts = assembly(pool, face, proto + ('Open' if opened else 'Closed'), state, 0,
                             profiles=profiles, pixels_per_tile=(bottom-top)/height)
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id=model_id, label=label, status='draft',
                   sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=RSI,
                   referenceState=base, sourceDirections=1, sourceSpriteOffset='0,0', spriteStates=poses,
                   parts=poses[base]['frames'][0]['parts'], description='See SOURCES_MAP_FILING_CABINETS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('FilingCabinets', 49000, 49099, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_filing_cabinets.py', entries, check)
