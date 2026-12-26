"""Reconstruct the glass jars, shaker lids and squeeze bottles from their RSI profiles."""
import argparse
import math

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE/'cmu_map_condiment_bottles.yml'
ROOT = '_RMC14/Objects/Consumable/Food/'
BOTTLES = (
    ('Salt','condiments','saltshakersmall',['RMCCondimentSmallSalt'],18),
    ('Pepper','condiments','peppermillsmall',['RMCCondimentSmallPepper'],18),
    ('Enzyme','condiments','enzyme',['RMCCondimentEnzyme'],10),
    ('Ketchup','condiments','ketchup',['RMCCondimentKetchup'],10),
    ('Empty','condiments','emptycondiment',['RMCCondiment','RMCCondimentSugar'],10),
    ('Franks','Sauces/franks','icon',['RMCCondimentHotsauceFranks'],13),
    ('Sriracha','Sauces/sriracha','icon',['RMCCondimentHotsauceSriracha'],12),
)


def sections(image,cap_bottom):
    # Revolve the width of each printed row around its own centre. Each column
    # retains exactly one source colour on the stepped circumference.
    alpha=np.asarray(image)[:,:,3]
    bands={}
    for y,row in enumerate(alpha):
        xs=np.flatnonzero(row)
        if not len(xs):
            continue
        left,right=xs[0],xs[-1]+1
        radius=(right-left)/2
        for x in xs:
            distance=x+.5-(left+right)/2
            half_pixels=round(2*math.sqrt(radius**2-distance**2))
            name=('Lid' if y<cap_bottom else 'Bottle')+f' band {half_pixels}'
            key=name,half_pixels/64
            if key not in bands:
                bands[key]=np.zeros(alpha.shape,bool)
            bands[key][y,x]=True
    return [(label,mask,-radius,radius) for (label,radius),mask in bands.items()]


def bottles(pool):
    source=Sources()
    for label,folder,state,refs,cap_bottom in BOTTLES:
        rsi=ROOT+folder+'.rsi'
        source.frame(rsi,state)
        meta=next(s for s in source.metadata[rsi]['states'] if s['name']==state)
        delays=meta.get('delays',[[1]])[0]
        frames=[]
        for i in range(len(delays)):
            image=source.frame(rsi,state,frame=i)
            parts=assembly(pool,image,label+str(i),state,0,profiles=sections(image,cap_bottom),pixels_per_tile=32)
            frames.append(dict(parts=parts))
        yield dict(type='cmu3DModel',id='CMU3DMapCondiment'+label,label=label+' condiment container',
                   status='draft',sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,
                   referenceState=state,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   placement='surface',parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
                   description='Painted bottle profile and lid. See SOURCES_MAP_CONDIMENT_BOTTLES.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('CondimentBottles',41980,42179,check)
    models=list(bottles(pool))
    pool.finish()
    export_batch(MODEL,'author_map_condiment_bottles.py',models,check)
