# CMU14 - saved fixture artwork and contact validation.
"""Dropped inflatable duck with a raised head and open center."""
import argparse
from copy import deepcopy

import build_models as bm
from collections import Counter
import numpy as np
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_lifebelts.yml'
OWNER = 'CMBeltInflatable'
ID = 'CMU3DMapInflatableDuck'
ART = '_RMC14/Objects/Clothing/Belt/inflatable.rsi'


def plates(image, region, power):
    """Peel off small foreground details, then span the covered pixels behind them."""
    pixels = np.array(image, dtype=np.int64)
    assert set(pixels[:,:,3].ravel()) == {0,255}
    code = pixels[:,:,0]*65536 + pixels[:,:,1]*256 + pixels[:,:,2]
    code[pixels[:,:,3]==0] = -2
    left,top,right,bottom = region
    code[:top,:] = code[bottom:,:] = -2
    code[:,:left] = code[:,right:] = -2
    while (code>=0).any():
        best = {}
        for y,x in zip(*np.where(code>=0)):
            color = code[y,x]
            l = r = x
            for b in range(y,bottom):
                if code[b,x] not in (color,-1):
                    break
                if b==y:
                    while l>left and code[b,l-1] in (color,-1):
                        l-=1
                    while r<right-1 and code[b,r+1] in (color,-1):
                        r+=1
                else:
                    for j in range(x-1,l-1,-1):
                        if code[b,j] not in (color,-1):
                            l=j+1
                            break
                    for j in range(x+1,r+1):
                        if code[b,j] not in (color,-1):
                            r=j-1
                            break
                if color not in code[b,l:r+1]:
                    continue
                crop = code[y:b+1,l:r+1]
                score = (int((crop==color).sum()), -crop.size)
                if color not in best or score>best[color][0]:
                    best[color] = score, tuple(map(int,(l,y,r+1,b+1,color)))
        counts = Counter(code[code>=0])
        _,rect = max(best.values(),key=lambda p:(p[0][0]/counts[p[1][4]]**power,*p[0]))
        l,t,r,b,color = rect
        code[t:b,l:r] = -1
        yield rect


def geometry(image):
    zones = [
        ('Head', (0,7,11,13), .155, .39),
        ('Neck', (0,13,11,17), .055, .285),
        ('Back', (11,13,32,17), 0, .157),
        ('Tube', (0,17,21,24), 0, .17),
        ('Shoulder', (21,17,32,24), .032, .165),
        ('Rim', (0,24,32,28), .078, .15),
    ]
    for name, bounds, base, height in zones:
        for i,(l,t,r,b,color) in enumerate(plates(image,bounds,.6)):
            z = height-i*.0005
            yield part(f'{name} {i}',[(l-16)/32,(16-b)/32,base],
                       [(r-16)/32,(16-t)/32,z],f'#{color:06X}')


def author(check):
    parts = list(geometry(Sources().frame(ART,'icon')))
    entry = dict(type='cmu3DModel',id=ID,label='Inflatable duck',status='draft',
                 referencePrototype=OWNER,sourcePrototypes=[OWNER],referenceRsi=ART,
                 referenceState='icon',sourceDirections=1,sourceSpriteRotates=True,
                 sourceSpriteOffset='0,0',useEntityRotation=True,placement='surface',parts=parts,
                 spriteStates={'icon':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                 description='See SOURCES_MAP_LIFEBELTS.md for dropped and worn states.')
    export_batch(MODEL,'author_map_lifebelts.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
