# CMU14 - saved fixture artwork and contact validation.
"""Exact material stacks with opaque relief over a continuous footprint."""
import argparse
import math

import numpy as np
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_supplycloth.yml'
ART = 'Objects/Materials/materials.rsi'
PROFILES = {'MaterialBones':'bones', 'MaterialDiamond':'diamond', 'MaterialDurathread':'durathread'}

# Front-to-back facet priority. The red channel distinguishes every opaque
# source ink in each of these palettes. Alpha edges are always separate.
ORDER = {
    'bones': [61,114,137,153,95],
    'bones_2': [61,114,153,137,95],
    'bones_3': [61,137,114,153,95],
    'diamond': [143,239,223,191,128],
    'diamond_2': [143,145,161,173,239,223,191,128],
    'diamond_3': [161,154,143,173,145,239,223,191,128],
}


def rectangles(mask, allowed):
    """Cover a color with rectangles allowed to extend beneath higher opaque facets."""
    candidates = {}
    for top in range(32):
        if not mask[top].any():
            continue
        good = np.ones(32,bool)
        for bottom in range(top+1,33):
            good &= allowed[bottom-1]
            if not good.any():
                break
            if not (good & mask[bottom-1]).any():
                continue
            edges = np.flatnonzero(np.diff(np.r_[False,good,False]))
            for l,r in edges.reshape(-1,2):
                if not (mask[top,l:r].any() and mask[bottom-1,l:r].any()):
                    continue
                y,x = np.nonzero(mask[top:bottom,l:r])
                ids = (y+top)*32+x+l
                candidates[sum(1<<int(i) for i in ids)] = (int(l+x.min()),top,int(l+x.max()+1),bottom)
    remaining = 0
    for key in candidates:
        remaining |= key
    while remaining:
        key = max(candidates,key=lambda k:(remaining & k).bit_count())
        remaining &= ~key
        yield candidates[key]


def diagonals(mask, allowed, solid):
    left = mask.copy()
    for length in range(16,1,-1):
        for sign in (1,-1):
            for y,x in zip(*np.nonzero(left)):
                end,ex = y+length-1,x+sign*(length-1)
                if end>=32 or ex<0 or ex>=32:
                    continue
                rows,cols = np.arange(y,end+1),np.arange(x,ex+sign,sign)
                if (left[rows,cols].all() and solid[rows[:-1],cols[1:]].all() and
                        solid[rows[1:],cols[:-1]].all()):
                    yield int(x),int(y),int(ex),int(end),sign
                    left[rows,cols] = False
    yield from rectangles(left,allowed)


def geometry(image, state, level):
    parts = []

    def add(rect, ink, height, label, low=0):
        l,t,r,b = rect[:4]
        extra = {}
        if len(rect)==5:
            # The bevel lies inside the silhouette and reaches the end pixel centers.
            cx,cy = (l+r+1)/2,(t+b+1)/2
            half = (b-t)/math.sqrt(2)+.2
            l,t,r,b = cx-half,cy-.49,cx+half,cy+.49
            extra['yaw'] = -45*rect[-1]
        if ink[3]<255:
            extra['singleSided'] = True
        parts.append(part(label+str(len(parts)),[(l-16)/32,(16-b)/32,low],
                          [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X%02X' % tuple(ink),**extra))

    height = .072+.032*level
    if state.startswith('durathread'):
        for l,t,r,b,ink in runs(image):
            add((l,t,r,b),ink,height-.016 if l<12 or r>21 else height,'Weave ')
        return parts

    raw = np.array(image)
    solid = raw[:,:,3]==255
    edge = raw.copy()
    edge[solid] = 0
    for l,t,r,b,ink in runs(Image.fromarray(edge)):
        add((l,t,r,b),ink,height-.014,'Edge ')
    colors = {c[0]:c for _,c in image.getcolors(1024) if c[3]==255}
    assert len(colors)==sum(c[3]==255 for _,c in image.getcolors(1024)) and set(colors)==set(ORDER[state])
    background = colors[ORDER[state][-1]]
    footprint = Image.fromarray(np.repeat(solid[:,:,None].astype(np.uint8)*255,4,axis=2))
    for l,t,r,b,_ in runs(footprint):
        add((l,t,r,b),background,height,'Body ')
    hidden = np.zeros((32,32),bool)
    for index,key in enumerate(ORDER[state][:-1]):
        mask = solid & (raw[:,:,0]==key)
        choices = (list(rectangles(mask,hidden|mask)),list(diagonals(mask,hidden|mask,solid)))
        for rect in min(choices,key=len):
            add(rect,colors[key],height+.004*(len(colors)-1-index),'Facet ',height)
        hidden |= mask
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
            description='See SOURCES_MAP_SUPPLYCLOTH.md for the equal-level stack layers.'))
    export_batch(MODEL,'author_map_supplycloth.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
