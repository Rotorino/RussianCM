# CMU14 - saved fixture artwork and contact validation.
"""Dropped heavy-duty and hyper cells with the original unshaded indicator."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_powerpacks.yml'
ART = '_RMC14/Objects/Power/cells.rsi'
WHITE = 'CMU3DMapBottledfill4X15Y17'
CELLS = {'cell':['RMCPowerCellAPC','RMCPowerCellAPCEmpty'], 'hpcell':['RMCPowerCellHyperEmpty']}


def models():
    src = Sources()
    for state, owners in CELLS.items():
        image = src.frame(ART,state)
        parts = []
        for l,t,r,b,c in runs(image):
            cap = l <= 12 or r >= 22
            height = .078 if cap else .109 - .018*abs((t+b)/2-18)/5
            parts.append(part('End cap' if cap else 'Housing',[(l-16)/32,(16-b)/32,0],
                              [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X%02X'%c))
        for l,t,r,b,c in runs(src.frame(ART,'o2')):
            for x in range(l,r):
                for y in range(t,b):
                    u,v = (x-15.5)/32,(15.5-y)/32
                    z, = [p['max'][2] for p in parts if p['min'][0]<u<p['max'][0] and p['min'][1]<v<p['max'][1]]
                    parts.append(part('Indicator',[(x-16)/32,(15-y)/32,z],[(x-15)/32,(16-y)/32,z+.004],
                                      '#%02X%02X%02X%02X'%c,surface=WHITE,surfaceAxis='XY',unshaded=True))
        yield dict(type='cmu3DModel',id='CMU3DMapHeadwear'+owners[0],label='Loose cell '+state,
                   status='draft',sourcePrototypes=owners,referencePrototype=owners[0],
                   referenceRsi=ART,referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',
                   useEntityRotation=True,sourceSpriteRotates=True,placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_POWERPACKS.md for battery layers.')


def author(check):
    export_batch(MODEL,'author_map_powerpacks.py',list(models()),check)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
