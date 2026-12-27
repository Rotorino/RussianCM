"""Model the standing brown and stowaway briefcases from their dropped icons."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_briefcases.yml'
FAMILIES = {'brown': ['RMCBriefcase', 'RMCBriefcasePaperPen'], 'suit': ['RMCBriefcaseStowAway']}


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for finish,prototypes in FAMILIES.items():
        rsi = '_RMC14/Objects/Storage/Briefcases/'+finish+'.rsi'
        image = source.frame(rsi,'icon')
        top = image.getbbox()[1]
        row = y-top
        profiles = [
            ('Handle', row<3, -.018,.018),
            ('Lid and hinge', row<=4, -.09,.09),
            ('Metal catches', (row<=6)&(((x>=8)&(x<=10))|((x>=21)&(x<=23))), -.103,.093),
            ('Lower seam', row==15, -.089,.089),
            ('Leather shell', row>=0, -.095,.095),
        ]
        parts = assembly(pool,image,finish.title(),'icon',0,profiles=profiles,pixels_per_tile=32)
        yield dict(type='cmu3DModel',id='CMU3DMap'+prototypes[0],label=finish+' briefcase',status='draft',
                   sourcePrototypes=prototypes,referencePrototype=prototypes[0],referenceRsi=rsi,
                   referenceState='icon',sourceDirections=1,sourceSpriteOffset='0,0',
                   sourceSpriteRotates=True,useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Source-painted carrying case. See SOURCES_MAP_BRIEFCASES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('Briefcases',47200,47299,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_briefcases.py',entries,check)
