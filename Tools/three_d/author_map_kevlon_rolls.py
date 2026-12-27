"""Four directional views of the mapped ice-colony poly kevlon roll."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief

MODEL = bm.WORLD_SOURCE / 'cmu_map_kevlon_rolls.yml'
RSI = 'CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi'
IDS = ['CMU3DMapKevlonRoll'+name for name in ('South','North','East','West')]


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for direction,uid in enumerate(IDS):
        pixels = np.asarray(source.frame(RSI,'kevlon_roll',direction))
        field = np.ones((32,32),int)
        # Woven fabric, two stitched borders and a raised wound end.
        if direction==0:
            field[(x<10)|(x>=21)] = 2
            distance = abs(y-4)
            roll = y<7
        else:
            field[(y<11)|(y>=22)] = 2
            roll = (x>=24) if direction==1 else (x<8) if direction==2 else (y>=23)
            distance = abs(x-26) if direction==1 else abs(x-6) if direction==2 else abs(y-24)
        field[roll] = 3
        field[roll & (distance<=1)] = 4
        field[roll & (distance==0)] = 5
        parts = cable_relief(pool,uid,pixels,field,[('Woven web',.021),('Bound hem',.030),
                            ('Roll edges',.068),('Winding',.104),('Spindle crown',.12)])
        yield dict(type='cmu3DModel',id=uid,label='Poly kevlon roll',status='draft',sourcePrototypes=[],
                   referencePrototype='CMSheetPlasteel1',referenceRsi=RSI,referenceState='kevlon_roll',
                   sourceDirections=4,referenceDirection=direction,directionalModels=IDS,
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   yawOffset=RSI_YAW_OFFSET[direction],placement='surface',parts=parts,
                   spriteStates={'kevlon_roll':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Ice-colony roll selected by its actual sprite. See SOURCES_MAP_KEVLON_ROLLS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('KevlonRolls',46550,46699,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_kevlon_rolls.py',entries,check)
