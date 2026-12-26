"""Solid phoron uses one fixed dropped sprite for all five stack sizes."""
import argparse

import build_models as bm
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_phoron.yml'
RSI = '_RMC14/Objects/Materials/Sheets/phoron.rsi'
BINDINGS = {'phoron': ['CMSheetPhoron' + suffix for suffix in ('1', '15', '25', '30')]}


def author(check):
    pool = FixtureSurfaces('Phoron', 36864, 53247, check)
    image = Sources().frame(RSI, 'phoron')
    assert image.getbbox() == (9, 14, 23, 22)
    assert image.crop(image.getbbox()).getchannel('A').getextrema() == (240, 240)
    parts = []
    for label, rect, height in (
        ('Back', (9, 14, 23, 15), .042),
        ('Left', (9, 15, 11, 20), .042),
        ('Right', (21, 15, 23, 20), .042),
        ('Face', (11, 15, 21, 20), .054),
        ('Edge', (9, 20, 23, 21), .037),
        ('Foot', (9, 21, 23, 22), .022),
    ):
        face = pool.crop(label, image, rect)
        parts.append(box(label, rect, 0, height, '#FFFFFF', face))
    pool.finish()
    entry = dict(type='cmu3DModel', id='CMU3DMapSheetPhoron', label='Solid phoron',
                 status='draft', sourcePrototypes=BINDINGS['phoron'], referencePrototype='CMSheetPhoron1',
                 referenceRsi=RSI, referenceState='phoron', sourceDirections=1,
                 sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                 placement='surface', parts=parts,
                 spriteStates={'phoron': dict(frames=[dict(parts=parts)], delays=[1])},
                 description='Fixed phoron sheet artwork. See SOURCES_MAP_PHORON.md.')
    export_batch(MODEL, 'author_map_phoron.py', [entry], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
