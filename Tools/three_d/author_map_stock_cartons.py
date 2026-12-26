"""Reconstruct folded cartons from the mapped printed storage sprites."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_stock_cartons.yml'
RSI = '_RMC14/Objects/Storage/boxes.rsi'
CARTONS = (
    ('Cardboard', 'Cardboard box', 'box', ['RMCBoxCardboard', 'RMCBoxRegulationTapesFull',
                                           'RMCBoxMousetraps', 'RMCBoxPaperCups', 'RMCBoxIngredients']),
    ('Pockets', 'Donk-pocket box', 'donk_kit', ['RMCBoxDonkpockets']),
    ('Beaker', 'Beaker box', 'beaker', ['RMCBoxBeaker']),
    ('ExoticCube', 'Exotic cube box', 'monkeycubebox', ['CMUExoticCubeBox']),
)


def author(check):
    source = Sources()
    pool = FixtureSurfaces('StockCartons', 52631, 52729, check, reuse_crops=True)
    models = []
    y = np.indices((32,32))[0]
    for key, label, state, owners in CARTONS:
        image = source.frame(RSI, state)
        top, bottom = image.getbbox()[1::2]
        profiles = [('Folded lid', y < top + 4, -.14, .15),
                    ('Carton seam', y == top + 4, -.148, .15),
                    ('Bottom fold', y >= bottom - 2, -.146, .15),
                    ('Printed carton', y >= 0, -.14, .15)]
        parts = assembly(pool, image, key, state, 0, profiles=profiles, pixels_per_tile=32)
        models.append(dict(type='cmu3DModel', id='CMU3DMapStockCarton'+key, label=label, status='draft',
                           sourcePrototypes=owners, referencePrototype=owners[0], referenceRsi=RSI,
                           referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                           sourceSpriteRotates=True, useEntityRotation=True, placement='surface', parts=parts,
                           spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                           description='See SOURCES_MAP_STOCK_CARTONS.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_stock_cartons.py', models, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
