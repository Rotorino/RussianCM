"""Build the three dropped CM pens, including the stock black-pen map override."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_desk_pens.yml'
RSI = '_RMC14/Objects/Misc/paper.rsi'
FAMILIES = [('CMPen','CMU3DPen','Black pen','pen'),
            ('CMPenClicky','CMU3DCMPenClickyInheritedMiscCloud','WEYA pen','weya_pen'),
            ('CMPenFountain','CMU3DCMPenFountainInheritedMiscCloud','Fountain pen','fountain_pen')]


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    poses = {}
    for _,_,_,state in FAMILIES:
        image = source.frame(RSI,state)
        pixels = np.asarray(image)
        _,top,_,bottom = image.getbbox()
        ink = pixels[:,:,3] > 0
        # The narrow, lower segment gives the barrel axis without the side clip.
        axis = np.median((x+y)[ink & (y >= bottom-4)])
        field = np.where(abs(x+y-axis) <= 1, 2, 1)
        field[(x+y > axis+2) & (y < bottom-3)] = 3
        field[y <= top+1] = 4
        field[y >= bottom-2] = 5
        parts = cable_relief(pool, state.title().replace('_',''), pixels, field,
                             [('Barrel flank',.032), ('Barrel crown',.052), ('Side clip',.062),
                              ('Cap',.057), ('Nib',.022)])
        verify_top_projection(pool,parts,pixels,state)
        poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
    for proto,mid,label,basis in FAMILIES:
        states = {state:poses[state] for state in (basis,'pen')}
        yield dict(type='cmu3DModel',id=mid,label=label,status='draft',sourcePrototypes=[proto],
                   referencePrototype=proto,referenceRsi=RSI,referenceState=basis,sourceDirections=1,
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                   parts=poses[basis]['frames'][0]['parts'],spriteStates=states,
                   description='Dropped writing instrument. See SOURCES_MAP_DESK_PENS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('DeskPens',48500,48599,check,reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_desk_pens.py',entries,check)
