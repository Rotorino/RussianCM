"""Author the disassembled table kits placed on the CMU maps."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_furniture_kits.yml'
TABLES = {'Tan':'tan', 'Almayer':'almayer', 'Gambling':'gamble', 'WoodPoor':'poor_wood', 'Reinforced':'reinforced'}


def furniture_kit(pool, sources, name, state):
    rsi = '_RMC14/Objects/Materials/table_parts.rsi'
    pixels = np.asarray(sources.frame(rsi,state))
    y,x = np.indices((32,32))
    field = np.ones((32,32),int)
    sections = [('Packed tabletop',.10),('Table edge',.12),('Folded leg pairs',.18)]
    if name in ('Tan','Almayer'):
        field[(x<=6)|(x>=26)|(y<=11)|(y>=23)] = 2
        leg = ((x>=18)&(x<=20) | (x>=23)&(x<=25)) & ((y<=15)|(y>=18))
    else:
        if name=='Gambling':
            # The dark felt center is set below the stepped, rounded rim.
            field[np.any(pixels[:,:,:3]!=pixels[15,15,:3],axis=2)] = 2
        elif name=='Reinforced':
            field[(x<=6)|(x>=26)|(y<=5)|(y>=24)] = 2
        else:
            field[(x<=4)|(x>=27)|(y<=6)|(y>=23)] = 2
        left,top = (20,9) if name=='WoodPoor' else (18,8)
        leg = (y>=top) & (((x>=left)&(x<left+3))|((x>=left+4)&(x<left+7)))
    field[leg] = 3
    parts = cable_relief(pool,name,pixels,field,sections)
    verify_top_projection(pool,parts,pixels,state)
    prototype = 'RMCTablePart'+name
    return dict(type='cmu3DModel',id='CMU3DMapFurnitureKit'+name,
                label=name+' table parts',status='draft',
                sourcePrototypes=[prototype],referencePrototype=prototype,referenceRsi=rsi,referenceState=state,
                sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',useEntityRotation=True,
                placement='surface',parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                description='Disassembled furniture. See SOURCES_MAP_FURNITURE_KITS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('FurnitureKits',42410,42459,check)
    sources=Sources()
    models=[furniture_kit(pool,sources,name,state) for name,state in TABLES.items()]
    pool.finish()
    export_batch(MODEL,'author_map_furniture_kits.py',models,check)
