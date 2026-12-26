# CMU14 - saved fixture artwork and contact validation.
"""Fallen canister with the original fracture and three partially transparent edge pixels."""
import argparse
from copy import deepcopy
import math

import numpy as np
from PIL import Image

import build_models as bm
from author_map_lifebelts import plates
from author_map_pressurevessels import ART
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_brokenvessel.yml'
OWNER = 'PlasmaCanisterBroken'
ID = 'CMU3DMapFallenCanister'
STATE = 'orange-1'


def geometry(image):
    opaque = image.copy()
    opaque.putalpha(image.getchannel('A').point(lambda x:255 if x==255 else 0))
    # Spanning the bands across the tank axis saves a part at the broken edge.
    bands = list(plates(opaque.transpose(Image.Transpose.ROTATE_270),(0,0,32,32),5))
    front = np.zeros((32,32))
    for i,(a,l,c,r,color) in enumerate(reversed(bands)):
        t,b = 32-c,32-a
        guard = l>=19
        radius = 6.5 if guard else 9
        edge = max(abs(t-21),abs(b-21))
        span = math.sqrt(max(1,radius**2-edge**2))
        z = max((9+span)/32,front[t:b,l:r].max()+.0006)
        front[t:b,l:r]=z
        base = 0 if t<=21<=b and not guard else (9-span)/32
        name = 'Guard' if guard else 'Shell'
        yield part(f'{name} {i}',[(l-16)/32,(16-b)/32,base],[(r-16)/32,(16-t)/32,z],f'#{color:06X}')
    # Keep the open edge free of opaque back plates.
    for y,x in zip(*np.where((np.asarray(image)[:,:,3]>0)&(np.asarray(image)[:,:,3]<255))):
        x,y=int(x),int(y)
        yield part(f'Torn lip {x}.{y}',[(x-16)/32,(15-y)/32,.245],[(x-15)/32,(16-y)/32,.33],
                   '#%02X%02X%02X%02X' % image.getpixel((x,y)),singleSided=True)


def author(check):
    parts=list(geometry(Sources().frame(ART,STATE)))
    entry=dict(type='cmu3DModel',id=ID,label='Broken orange canister',status='draft',
               sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=ART,referenceState=STATE,
               sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
               parts=parts,spriteStates={STATE:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
               description='See SOURCES_MAP_BROKENVESSEL.md for the inferred lying profile.')
    export_batch(MODEL,'author_map_brokenvessel.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
