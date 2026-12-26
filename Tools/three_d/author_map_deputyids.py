# CMU14 - saved fixture artwork and contact validation.
"""Embossed CMB badges and the original six shades of the stamped face."""
from functools import lru_cache
import argparse

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch


MODEL = bm.WORLD_SOURCE/'cmu_map_deputyids.yml'
ART = '_RMC14/Objects/CMIDs/cmb_deputy.rsi'
PREFIX = 'CMU3DMapDeputyID'
OWNERS = ('RMCIDCardCMBDeputy','RMCIDCardCMBRiotOfficer')


def relief(image):
    """Choose a base color and successive splits for each opaque rectangle.

    Compare both cut directions with painting the entire region first.
    Retain the backing beneath each mark and leave transparent corners open.
    """
    colors=[c for _,c in sorted(image.getcolors(),reverse=True) if c[3]]
    assert all(c[3]==255 for c in colors)
    ids={c:i+1 for i,c in enumerate(colors)}
    palette=range(len(ids)+1)
    lookup=[ids.get(image.getpixel((x,y)),0) for y in range(image.height) for x in range(image.width)]
    @lru_cache(None)
    def region(l,t,r,b):
        if r-l==b-t==1:
            color=lookup[t*image.width+l]
            return [0 if j==color else 1 for j in palette],color==0,None,color
        options=[999]*len(palette)
        cuts=[None]*len(palette)
        for x in range(l+1,r):
            a,left,_,_=region(l,t,x,b)
            c,right,_,_=region(x,t,r,b)
            empty=left or right
            for j in palette:
                if a[j]+c[j]<options[j]:
                    options[j]=a[j]+c[j];cuts[j]=(x,0)
        for y in range(t+1,b):
            a,left,_,_=region(l,t,r,y)
            c,right,_,_=region(l,y,r,b)
            empty=left or right
            for j in palette:
                if a[j]+c[j]<options[j]:
                    options[j]=a[j]+c[j];cuts[j]=(0,y)
        fill=None
        if not empty:
            fill=min(range(1,len(palette)),key=options.__getitem__)
            for j in palette:
                if 1+options[fill]<options[j]:
                    options[j]=1+options[fill];cuts[j]=None
        return options,empty,cuts,fill
    def paint(l,t,r,b,old=0,level=0):
        costs,_,cuts,fill=region(l,t,r,b)
        if not costs[old]:
            return
        if not cuts or not cuts[old]:
            assert fill
            yield (l,t,r,b,colors[fill-1],level)
            if not cuts:return
            old=fill
            level+=1
        x,y=cuts[old]
        yield from paint(l,t,x or r,y or b,old,level)
        yield from paint(x or l,y or t,r,b,old,level)
    result=list(paint(*image.getbbox()))
    region.cache_clear()
    return result


def geometry(image):
    blocks = relief(image)
    for l,t,r,b,c,level in blocks:
        bottom = round(.017 + level*.001,6) if level else 0
        covered = any(layer>level and left<r and right>l and start<b and end>t
                      for left,start,right,end,_,layer in blocks)
        top = round(.018 + level*.001,6) if covered else .024
        label='Stamp' if level else 'Base'
        yield part(f'{label} {l}.{t}.{level}',[(l-16)/32,(16-b)/32,bottom],
                   [(r-16)/32,(16-t)/32,top],'#%02X%02X%02X%02X'%c)


def author(check):
    parts=list(geometry(Sources().frame(ART,'icon')))
    entries=[dict(type='cmu3DModel',id=PREFIX+owner.removeprefix('RMCIDCardCMB'),status='draft',
                  label=owner,referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=ART,
                  referenceState='icon',sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                  useEntityRotation=True,placement='surface',parts=parts,
                  spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                  description='See SOURCES_MAP_DEPUTYIDS.md for the dropped badge.')
             for owner in OWNERS]
    export_batch(MODEL,'author_map_deputyids.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
