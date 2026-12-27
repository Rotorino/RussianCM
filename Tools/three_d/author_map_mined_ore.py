"""Build the six mined ore sprites placed loose on CMU maps."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_mined_ore.yml'
RSI = '_RMC14/Objects/Materials/ore.rsi'
FAMILIES = {'iron': ('RMCIronOre1','RMCIronOre'), 'diamond': ('RMCDiamondOre1',),
            'uranium': ('RMCUraniumOre1',), 'gold': ('RMCGoldOre1',),
            'coal': ('RMCCoal1',), 'silver': ('RMCSilverOre1',)}


def models(pool):
    source = Sources()
    for state, refs in FAMILIES.items():
        pixels = np.asarray(source.frame(RSI, state))
        ink = pixels[:, :, 3] > 0
        padded = np.pad(ink, 1)
        inner = padded[1:-1, :-2] & padded[1:-1, 2:] & padded[:-2, 1:-1] & padded[2:, 1:-1]
        brightness = pixels[:, :, :3].astype(int).sum(axis=2)
        shadow, highlight = np.percentile(brightness[ink], [35, 75])
        field = np.where(inner, 2, 1)
        field[inner & (brightness > shadow)] = 3
        field[inner & (brightness >= highlight)] = 4
        crown = {'coal':.137,'diamond':.162,'gold':.133,'iron':.128,'silver':.114,'uranium':.147}[state]
        sections = [('Fracture edge', crown*.34), ('Lower facet', crown*.61),
                    ('Upper facet', crown*.82), ('Exposed ridge', crown)]
        parts = cable_relief(pool, state.title(), pixels, field, sections)
        verify_top_projection(pool, parts, pixels, state)
        yield dict(type='cmu3DModel', id='CMU3DMap'+refs[0], label=state.title()+' ore', status='draft',
                   referencePrototype=refs[0], sourcePrototypes=list(refs), referenceRsi=RSI,
                   referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                   sourceSpriteRotates=True,useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Source ore silhouette and fracture faces. See SOURCES_MAP_MINED_ORE.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('MinedOre',48000,48099,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_mined_ore.py',entries,check)
