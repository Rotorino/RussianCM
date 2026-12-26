"""Runed lodge stacks, including the staggered lower courses."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_hunter_sandstone.yml'
RSI = 'CMU14/Yautja/Lodge/sandstone.rsi'
OWNER = 'CMUSheetRunedSandstone'
STATES = ('runed','runed_2','runed_3','runed_4')


def slabs(pool, source, count, state):
    image = source.frame(RSI,state)
    alpha = np.asarray(image)[:,:,3]
    y,x = np.indices(alpha.shape)
    field = np.zeros_like(x)
    # Each successive source layer protrudes four rows below the previous
    # course, with the side reveals alternating at the printed offsets.
    origins = {1:[7], 2:[6,7], 3:[6,5,7], 4:[6,7,5,7]}[count]
    top = image.getbbox()[1]
    for i,left in enumerate(origins):
        mask = (x>=left) & (x<left+18) & (y>=top+4*i) & (y<top+4*i+10)
        field[mask & (field==0)] = count-i
    assert np.array_equal(field>0,alpha>0)
    parts = []
    for i,(rect,height) in enumerate(rectangles(field)):
        l,t,r,b = rect
        texture = pool.crop('Tier'+str(count)+'Patch'+str(i),image,rect)
        parts.append(part('Sandstone course '+str(height),[(l-16)/32,(16-b)/32,0],
                          [(r-16)/32,(16-t)/32,height*.0125],'#FFFFFF',surface=texture,surfaceAxis='XY'))
    return parts


def author(check):
    pool = FixtureSurfaces('HunterSandstone',49798,53247,check,reuse_crops=True)
    source = Sources()
    poses = {s:dict(frames=[dict(parts=slabs(pool,source,i,s))],delays=[1])for i,s in enumerate(STATES,1)}
    model = dict(type='cmu3DModel',id='CMU3DMapHunterMaterialRunedSandstone',label='Runed sandstone',status='draft',
                 sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=RSI,referenceState=STATES[-1],
                 sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset=[0,0],useEntityRotation=True,
                 placement='surface',parts=poses[STATES[-1]]['frames'][0]['parts'],spriteStates=poses,
                 description='See SOURCES_MAP_HUNTER_MATERIALS.md for the lodge stack levels.')
    pool.finish()
    export_batch(MODEL,'author_map_hunter_sandstone.py',[model],check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
