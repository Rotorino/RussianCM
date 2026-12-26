"""Build the white hardhat and the red firefighter and mining helmets."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly, verify_front_projection
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_industrial_hardhats.yml'
FAMILIES = {'white': ['RMCHardhatWhite'], 'red': ['RMCHardhatRed','RMCHardhatRedTMCC']}


def models(pool):
    source = Sources()
    y, x = np.indices((32,32))
    for color, prototypes in FAMILIES.items():
        rsi = '_RMC14/Objects/Clothing/Head/Helmets/Hardhats/' + color + '.rsi'
        image = source.frame(rsi,'icon')
        name = color.title() + 'Hardhat'
        profiles = [
            ('Lamp housing', (x>=14)&(x<18)&(y>=11)&(y<15), -.154, -.112),
            ('Guard lenses', (y>=17)&(y<=19)&(x>=13)&(x<19), -.12, -.105),
            ('Face guard', y>=18, -.11, -.078),
            ('Guard rim', y==17, -.135, -.106),
            ('Brim returns', (y>=15)&((x<=11)|(x>=20)), -.158, .118),
            ('Front brim', y>=15, -.19, -.08),
            ('Crown cap', y==10, -.057, .061),
            ('Side returns', (x<=12)|(x>=19), -.088, .10),
            ('Raised shell', y<=11, -.077, -.051),
            ('Front shell', y>=0, -.115, -.086)
        ]
        # The white helmet ends at the brim. Only the red source has a face guard.
        if color == 'white':
            profiles = [p for p in profiles if p[0] not in ('Guard lenses','Guard rim','Face guard')]
        parts = assembly(pool,image,name,'icon',0,profiles=profiles,pixels_per_tile=32)
        for piece in list(parts):
            if piece.get('surface') or piece['label'] not in ('Front brim','Raised shell','Front shell'):
                continue
            # The rear shell joins the cap and both returns around an open underside.
            near, far = piece['min'].copy(), piece['max'].copy()
            near[1], far[1] = -far[1], -near[1]
            if piece['label']=='Front brim':
                far[1] = .118
            parts.append(dict(piece, label='Rear '+piece['label'].lower(), min=near, max=far))
        verify_front_projection(pool,parts,image,32,name)
        yield dict(type='cmu3DModel',id='CMU3DMap'+name,label=color.title()+' industrial helmet',
                   status='draft',sourcePrototypes=prototypes,referencePrototype=prototypes[0],
                   referenceRsi=rsi,referenceState='icon',sourceDirections=1,sourceSpriteOffset='0,0',
                   sourceSpriteRotates=True,useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Source-painted shell, brim and headlamp. See SOURCES_MAP_INDUSTRIAL_HARDHATS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('IndustrialHardhats',47000,47099,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_industrial_hardhats.py',entries,check)
