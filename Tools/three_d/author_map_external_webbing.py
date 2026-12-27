"""Author the brown and olive external webbing from their dropped world sprites."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_external_webbing.yml'
FAMILIES = {'RMCOuterClothingExternalWebbingBrown':'external_webbing_brown',
            'RMCOuterClothingExternalWebbing':'external_webbing'}


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for proto,folder in FAMILIES.items():
        rsi = '_RMC14/Objects/Clothing/OuterClothing/Misc/'+folder+'.rsi'
        pixels = np.asarray(source.frame(rsi,'icon'))
        field = np.select([y<11,y<16,y<18,y==21,(x<14)|(x>18)],[1,2,3,4,5],default=6)
        sections = [('Folded shoulder ends',.041),('Shoulder straps',.029),('Waist web',.038),
                    ('Pocket binding',.047),('Side pouches',.079),('Center pouch',.087)]
        parts = cable_relief(pool,proto,pixels,field,sections)
        verify_top_projection(pool,parts,pixels,proto)
        yield dict(type='cmu3DModel',id='CMU3DMap'+proto,status='draft',
                   label='Brown external webbing' if folder.endswith('_brown') else 'Olive external webbing',
                   referencePrototype=proto,sourcePrototypes=[proto],referenceRsi=rsi,referenceState='icon',
                   sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   placement='surface',parts=parts,spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Source-shaped straps and three pouches. See SOURCES_MAP_EXTERNAL_WEBBING.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('ExternalWebbing',47400,47499,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_external_webbing.py',entries,check)
