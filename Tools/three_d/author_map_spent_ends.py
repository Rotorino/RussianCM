"""Map litter with the original burnt paper, crushed leaf and scattered ash."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_spent_ends.yml'
ROOT = '_RMC14/Objects/Consumable/Smokeables/'
OWNERS = {'RMCCigaretteSpent': ROOT+'Cigarettes/unfiltered_roll.rsi',
          'CMTarbackCigarSpent': ROOT+'Cigars/tarback.rsi'}


def author(check):
    pool = FixtureSurfaces('SpentEnds', 51178, 51201, check, reuse_crops=True)
    source = Sources()
    y,x = np.indices((32,32))
    entries = []
    for owner,rsi in OWNERS.items():
        pixels = np.asarray(source.frame(rsi,'burnt-icon'))
        field = np.ones((32,32), dtype=int)
        if owner == 'RMCCigaretteSpent':
            field[(x > 15) & (x < 19)] = 2
            levels = [('Crimped ends',.034), ('Short roll',.051)]
        else:
            field[(x >= 9) & (x+y >= 32) & (x+y <= 36)] = 2
            field[(x >= 11) & (x+y >= 33) & (x+y <= 35)] = 3
            levels = [('Loose ash',.008), ('Crushed leaf',.029), ('Rolled wrapper',.061)]
        parts = cable_relief(pool, owner, pixels, field, levels)
        verify_top_projection(pool, parts, pixels, owner)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapEnd'+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                            referenceState='burnt-icon', sourceDirections=1, sourceSpriteOffset=[0,0],
                            description='See SOURCES_MAP_SPENT_ENDS.md for burnt litter credits.',
                            placement='surface', sourceSpriteRotates=True, useEntityRotation=True,
                            parts=parts, spriteStates={'burnt-icon':dict(frames=[dict(parts=parts)], delays=[1])}))
    pool.finish()
    export_batch(MODEL, 'author_map_spent_ends.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
