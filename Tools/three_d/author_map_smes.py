"""Build the placed empty SMES and its three independently visualized indicators."""
import argparse
import math

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_smes.yml'
RSI = '_RMC14/Structures/Power/smes.rsi'
ID = 'CMU3DMapEmptySMES'
PROTOTYPE = 'CMSMESEmpty'
INPUT = ('smes-oc0','smes-oc1')
OUTPUT = ('smes-op1','smes-op2')
CHARGE = tuple(f'smes-og{i}' for i in range(1,6))


def model(pool):
    source = Sources()
    image = source.frame(RSI, 'smes')
    pixels = np.asarray(image).astype(int)
    y,x = np.indices((32,32))
    profiles = [('Front control panel', (x>=11)&(x<21)&(y>=18)&(y<29), -.35, .29)]
    for left in range(2,30,4):
        band = (x>=left)&(x<left+4)
        radius = .32 * math.sqrt(1-((left+2-16)/14)**2)
        profiles.extend([(f'Conduit {left}', band&(pixels[:,:,0] > pixels[:,:,2]+22)&(x<11), -radius-.035, radius),
                         (f'Casing rim {left}', band&(y<14), -radius-.016, radius+.016),
                         (f'Barrel {left}', band, -radius, radius)])
    body = assembly(pool, image, 'SMES', 'smes', 0, profiles=profiles, pixels_per_tile=26)
    overlays = {}
    for states, depth in ((CHARGE,-.355),(INPUT,-.360),(OUTPUT,-.365)):
        for state in states:
            layer = source.frame(RSI, state)
            if not (rect := layer.getbbox()):
                # The discharging output layer is present but completely clear.
                overlays[state] = []
                continue
            l,t,r,b = rect
            ink = pool.crop(state.replace('-',''), layer, rect)
            overlays[state] = [part(state, [(l-16)/32,depth,(32-b)/26],
                                    [(r-16)/32,depth+.003,(32-t)/26], '#FFFFFF',
                                    surface=ink,surfaceAxis='XZ',unshaded=True)]
    idle = body + overlays[INPUT[0]] + overlays[OUTPUT[0]]
    poses = {name:dict(frames=[dict(parts=body+lamps)],delays=[1]) for name,lamps in overlays.items()}
    poses['smes'] = dict(frames=[dict(parts=idle)],delays=[1])
    return dict(type='cmu3DModel', id=ID, label='Empty SMES', status='draft', sourcePrototypes=[PROTOTYPE],
                referencePrototype=PROTOTYPE, referenceRsi=RSI, referenceState='smes', sourceDirections=1,
                sourceSpriteOffset='0,0', parts=idle, spriteStates=poses,
                description='Cylindrical storage unit and source indicator panels. See SOURCES_MAP_SMES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('SMES',45450,45549,check)
    entries = [model(pool)]
    pool.finish()
    export_batch(MODEL, 'author_map_smes.py', entries, check)
