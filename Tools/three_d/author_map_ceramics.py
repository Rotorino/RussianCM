# CMU14 - saved fixture artwork and contact validation.
"""Four ceramic disposal views, with the stock cistern lights and bowl water."""
import argparse
from copy import deepcopy
from functools import lru_cache

import numpy as np

import build_models as bm
from sprite_states import CERAMIC_POSES as POSES
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

ART = 'Structures/Furniture/toilet.rsi'
OWNERS = ['ToiletEmpty', 'ToiletDirtyWater']
MODEL = bm.WORLD_SOURCE/'cmu_map_ceramics.yml'
IDS = ['CMU3DMapCeramic'+d for d in ('South','North','East','West')]

def panels(image):
    """Choose the smallest split or raised inlay for each rectangular section.

    A blank region has no solid. A painted background may bridge a detail only
    inside an opaque section. Inlays start on its outward face without overlap.
    """
    rgba = np.array(image)
    colors = sorted(c for _,c in image.getcolors() if c[3])
    pixels = np.zeros((32,32), int)
    for i, color in enumerate(colors, 1):
        pixels[(rgba == color).all(2)] = i

    @lru_cache(None)
    def split(l, t, r, b, base, fill=True):
        region = pixels[t:b,l:r]
        mask = region != base
        if not mask.any():
            return ()
        rows = np.flatnonzero(mask.any(1))
        cols = np.flatnonzero(mask.any(0))
        if rows[0] or cols[0] or rows[-1] < b-t-1 or cols[-1] < r-l-1:
            return split(l+int(cols[0]), t+int(rows[0]), l+int(cols[-1])+1, t+int(rows[-1])+1, base)
        if (region == region[0,0]).all():
            return ((l,t,r,b,colors[region[0,0]-1],bool(base)),)
        options = []
        if fill and not base and region.min() > 0:
            counts = np.bincount(region.ravel())
            for index in sorted(set(region[::max(1,b-t-1),::max(1,r-l-1)].flat)):
                if counts[index] >= 4:
                    options.append(((l,t,r,b,colors[index-1],False),)+split(l,t,r,b,int(index),False))
        for x in np.flatnonzero((region[:,1:] != region[:,:-1]).any(0)):
            k = l+int(x)+1
            options.append(split(l,t,k,b,base)+split(k,t,r,b,base))
        for y in np.flatnonzero((region[1:] != region[:-1]).any(1)):
            k = t+int(y)+1
            options.append(split(l,t,r,k,base)+split(l,k,r,b,base))
        return min(options, key=len)

    result = sum((split(0,t,32,b,0) for t,b in ((0,14),(14,22),(22,32))), ())
    split.cache_clear()
    return result


def geometry(direction, image, cells, lamp):
    bottom = image.getbbox()[3]
    side = direction >= 2
    led = lamp.getbbox()[:2] if lamp else None
    for l,t,r,b,color,raised in cells:
        if led and l <= led[0] < r and t <= led[1] < b and image.getpixel(led) == color:
            assert r-l == b-t == 1
            color = lamp.getpixel(led)
        x, u = (l,r) if direction != 3 else (32-r,32-l)
        if t >= 22:
            name, front, rear = 'Pedestal', -.184, .184
        elif t >= 14:
            name, front, rear = 'Bowl', -.25, .25
        else:
            name, front, rear = 'Cistern', -.25, .25
        if not side:
            if direction == 0:
                front, rear = ((.09,.36) if t < 14 else (-.36,.21) if t < 22 else (-.24,.16))
            else:
                front, rear = ((-.36,-.09) if t < 14 else (-.22,.36) if t < 22 else (-.16,.24))
        if raised:
            front, rear = front-.004, front
        elif side and x >= 13 and u <= 24 and b <= 17:
            # Hollow behind the visible lip. The counterpart is the far rim.
            name, rear = 'Seat lip', -.154
            yield part(f'Far rim {l}.{t}', [(l-16)/32,.154,(bottom-b)/32],
                       [(r-16)/32,.25,(bottom-t)/32], '#%02X%02X%02X'%color[:3])
        yield part(f'{name} {l}.{t}'+(' inlay' if raised else ''),
                   [(l-16)/32,front,(bottom-b)/32], [(r-16)/32,rear,(bottom-t)/32],
                   '#%02X%02X%02X'%color[:3])


def author(check):
    source = Sources()
    entries = []
    for i, name in enumerate(IDS):
        poses = {}
        cache = {}
        for key,(state,indicator) in POSES.items():
            image = source.frame(ART,state,i)
            lamp = source.frame(ART,indicator,i) if indicator else None
            if image.tobytes() not in cache:
                cache[image.tobytes()] = panels(image)
            parts = list(geometry(i,image,cache[image.tobytes()],lamp))
            assert len(parts) <= 128, (name,key,len(parts))
            poses[key] = dict(frames=[dict(parts=parts)],delays=[1])
        entries.append(dict(type='cmu3DModel',id=name,status='draft',label='Ceramic disposal toilet',
            sourcePrototypes=OWNERS if i==0 else [],referencePrototype=OWNERS[0],referenceRsi=ART,
            referenceState='disposal',sourceDirections=4,referenceDirection=i,directionalModels=IDS,
            sourceSpriteOffset='0,0',useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[i],
            placement='floor',spriteStates=poses,parts=deepcopy(poses['disposal']['frames'][0]['parts']),
            description='Cistern, rim and pedestal with separate pressure and power appearances. See SOURCES_MAP_CERAMICS.md.'))
    export_batch(MODEL,'author_map_ceramics.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
