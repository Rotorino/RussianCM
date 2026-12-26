# CMU14 - saved fixture artwork and contact validation.
"""Diagonal lengths of dressed timber in the three stock pile sizes."""
import argparse
import math

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_stockboards.yml'
ART = 'Objects/Materials/materials.rsi'
PROFILES = {'MaterialWoodPlank':'wood'}


def geometry(image, state, level):
    # Coordinate along each plank is (x+y)/sqrt(2). Adjacent strips
    # therefore share a face at half the perpendicular pixel spacing.
    parts = []
    scale = math.sqrt(.5)
    for x in range(32):
        for y in range(32):
            ink = image.getpixel((x, y))
            if not ink[3] or (x and y and image.getpixel((x-1, y-1)) == ink):
                continue
            n = 1
            while max(x, y)+n < 32 and image.getpixel((x+n, y+n)) == ink:
                n += 1
            u, v = x + n/2 - 16, 16 - y - n/2
            a, b = (n-.5)*scale, scale/2
            # The dark bevels meet the broad grain slightly below the top.
            height = .066 + level*.052 + {112:0, 158:.004, 183:.008}[ink[0]]
            parts.append(part(f'Grain {x}.{y}', [(u-a)/32,(v-b)/32,0],
                              [(u+a)/32,(v+b)/32,height], '#%02X%02X%02X%02X'%ink, yaw=-45))
    return parts


def author(check):
    entries = []
    src = Sources()
    for owner,prefix in PROFILES.items():
        states = [prefix,prefix+'_2',prefix+'_3']
        poses = {state:dict(frames=[dict(parts=geometry(src.frame(ART,state),state,level))],delays=[1])
                 for level,state in enumerate(states)}
        entries.append(dict(type='cmu3DModel',id='CMU3DMapSupply'+owner,label=owner,status='draft',
            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=ART,referenceState=states[-1],
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            placement='surface',parts=poses[states[-1]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_STOCKBOARDS.md for the equal-level stack layers.'))
    export_batch(MODEL,'author_map_stockboards.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
