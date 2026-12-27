"""Build the dropped world poses of the five mapped high-visibility vests."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_hazard_vests.yml'
FAMILIES = {'RMCHazardVest':'orange', 'RMCHazardVestBlue':'blue', 'RMCHazardVestBlack':'black',
            'RMCHazardVestYellow':'yellow', 'RMCHazardVestTMCC':'tmcc'}


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for proto,folder in FAMILIES.items():
        rsi = '_RMC14/Objects/Clothing/OuterClothing/HazardVests/'+folder+'.rsi'
        image = source.frame(rsi,'icon')
        pixels = np.asarray(image)
        # The dropped front has two shoulder seams, separate forepanels and
        # two folded pocket/waist bands. Transparent openings stay open.
        field = np.ones((32,32),int)
        field[(x<=13)|(x>=17)] = 2
        field[(y<=13)&((x<=13)|(x>=17))] = 3
        field[(y>=16)&(y<=17)] = 4
        parts = cable_relief(pool,folder.title(),pixels,field,[('Back fabric',.024),('Forepanel',.041),
                             ('Shoulder fold',.054),('Waist band',.048)])
        verify_top_projection(pool,parts,pixels,proto)
        yield dict(type='cmu3DModel',id='CMU3DMap'+proto,label=folder.title()+' hazard vest',status='draft',
                   sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,referenceState='icon',
                   sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   placement='surface',parts=parts,spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Loose folded vest, source colors and cutouts. See SOURCES_MAP_HAZARD_VESTS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('HazardVests',46800,46899,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_hazard_vests.py',entries,check)
