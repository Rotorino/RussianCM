# CMU14 - saved fixture artwork and contact validation.
"""Covered atmospheric connector plates. Exposed pipes stay with the stock visualizer."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_gasports.yml'
ART = 'Structures/Piping/Atmospherics/gascanisterport.rsi'
ID = 'CMU3DMapGasPort'
PROFILES = ('GasPort','CMUGasPort')
STATE = 'gasCanisterPort'


def geometry(image):
    for l,t,r,b,c in runs(image):
        if 10<=l and r<=21 and 10<=t and b<=22:
            label,top = 'Coupling',.054
        elif t>=12 and b<=19:
            label,top = 'Latch',.042
        elif c[0]==19:
            label,top = 'Skirt',.019
        else:
            label,top = 'Collar',.032
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,top],'#%02X%02X%02X' % c[:3])


def author(check):
    parts = list(geometry(Sources().frame(ART,STATE)))
    entry = dict(type='cmu3DModel',id=ID,label='Covered connector port',status='draft',
                 referencePrototype=PROFILES[0],sourcePrototypes=list(PROFILES),referenceRsi=ART,
                 referenceState=STATE,sourceDirections=1,sourceSpriteRotates=True,
                 sourceSpriteOffset='0,0',useEntityRotation=True,placement='floor',parts=parts,
                 spriteStates={STATE:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                 description='See SOURCES_MAP_GASPORTS.md for the inferred coupling depth.')
    export_batch(MODEL,'author_map_gasports.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
