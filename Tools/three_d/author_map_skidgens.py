# CMU14
"""The static 15 kW unit, including angled rails around the open frame."""
import argparse
import math

import numpy as np

import build_models as bm
from author_map_supplycloth import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_skidgens.yml'
RSI = 'Structures/Power/power.rsi'
ID = 'CMU3DMapSkidGenerator'
OWNER = 'GeneratorBasic15kW'


def members(mask, allowed):
    # Diagonal frame members can pass behind previously painted details.
    y, x = np.indices(mask.shape)
    choices = {}
    for l,t,r,b in rectangles(mask, allowed):
        choices[(0,l,t,r,b)] = (x >= l) & (x < r) & (y >= t) & (y < b)
    for slope in (-1, 1):
        for row,col in zip(*np.nonzero(mask)):
            for length in range(1,17):
                end = col + length*slope
                if not 0 <= end < 32 or row+length >= 30 or not allowed[row+length,end]:
                    break
                if mask[row+length,end]:
                    choices[(slope,int(col),int(row),length)] = (
                        (x-col == slope*(y-row)) & (y >= row) & (y <= row+length))
    remaining = mask.copy()
    while remaining.any():
        key = max(choices, key=lambda k: np.count_nonzero(choices[k] & remaining))
        remaining &= ~choices[key]
        yield key


def frame(image):
    pixels = np.array(image)
    hidden = np.zeros((32,32), bool)
    colors = [c for n,c in sorted(image.getcolors()) if c[3]]
    for i,rgba in enumerate(colors):
        mask = (pixels == rgba).all(2)
        for slope,l,t,*size in members(mask, hidden | mask):
            if slope:
                length, = size
                cx,cz = l-15.5+slope*length/2, 30.5-t-length/2
                half = length/math.sqrt(2)+.45
                x1,x2,z1,z2 = cx-half,cx+half,cz-.44,cz+.44
            else:
                r,b = size
                x1,x2,z1,z2 = l-16,r-16,31-b,31-t
            # The outer guard and skid run deeper than the inset engine.
            guard = l >= 24 or t < 10 or t >= 28 or l < 5
            back = .325 if guard else .19 if t >= 18 else .135
            label = 'Tubular frame' if guard else 'Control panel' if t < 19 else 'Motor'
            yield part(label,[x1/32,-.34+i*.002,z1/32],[x2/32,back,z2/32],
                       '#%02X%02X%02X'%rgba[:3],pitch=-45*slope)
        hidden |= mask
    assert np.array_equal(hidden, pixels[:,:,3] == 255)


def models():
    parts = list(frame(Sources().frame(RSI, 'generator')))
    yield dict(type='cmu3DModel', id=ID, label='15 kW generator', status='draft',
               sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=RSI,
               referenceState='generator', sourceDirections=1, sourceSpriteOffset='0,0',
               sourceSpriteRotates=True, useEntityRotation=True, parts=parts,
               spriteStates={'generator':dict(frames=[dict(parts=parts)], delays=[1])},
               description='See SOURCES_MAP_SKIDGENS.md for the open guard and control panel.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(MODEL, 'author_map_skidgens.py', models(), parser.parse_args().check)
