# CMU14 - map fixture review.
"""Laboratory jar cabinets with recessed rows and a stepped side housing."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_map_storage_crates import NEAR, DEPTH
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_jarshelves.yml'
RSI = '_RMC14/Structures/alien_autopsy.rsi'
STATES = ('jarshelf_9','jarshelf_0')


def cabinet(pool, state, image):
    pixels = np.asarray(image)
    field = np.where(pixels[:,:,3],pixels.copy().view('<u4').reshape(32,32),0)
    parts = []

    def paint(label, area, deck=False, step=0, advance=0):
        l,t,r,b = area
        mask = np.zeros_like(field)
        mask[t:b,l:r] = field[t:b,l:r]
        field[t:b,l:r] = 0
        for (a,u,c,v),_ in rectangles(mask):
            if deck:
                low = [(a-16)/32,NEAR+(8-v)*DEPTH,22/16-.01]
                high = [(c-16)/32,NEAR+(8-u)*DEPTH,22/16]
            else:
                low = [(a-16)/32,NEAR+step,(30-v)/16]
                high = [(c-16)/32,NEAR+advance,min((30-u)/16,22/16-.01)]
            parts.append(part(label,low,high,'#%02X%02X%02X'%tuple(pixels[u,a,:3])))

    # The roof is four source rows deep, with the side module set back two.
    paint('Housing roof',(1,4,31,8),deck=True)
    parts.append(part('Cabinet back',[-15/32,NEAR+.17,0],[10/32,NEAR+3.5*DEPTH,22/16-.01],'#686664'))
    parts.append(part('Side casing',[10/32,NEAR+.065,1/16],[14/32,NEAR+2*DEPTH,22/16-.01],'#676765'))
    parts.append(part('Side return',[14/32,NEAR+.065,1/16],[15/32,NEAR+DEPTH,22/16-.01],'#676765'))
    paint('Vented panel',(26,8,31,29),step=.032,advance=.065)
    paint('Header',(1,8,26,14),advance=.17)
    paint('Left rail',(1,14,4,30),advance=.17)
    paint('Right rail',(23,14,26,30),advance=.17)
    for col in (4,11,18):
        if col != 18:
            paint('Upright',(col+5,14,col+7,30),advance=.17)
        for row in (15,20,25):
            # Each recess repeats exactly, including the lighting marks.
            rect = (col,row,col+5,row+4)
            assert np.array_equal(pixels[row:row+4,col:col+5],pixels[15:19,4:9])
            ink = pool.crop('Jar'+state[-1],image,rect)
            field[row:row+4,col:col+5] = 0
            depth = .022 if state == 'jarshelf_9' else .046
            parts.append(part('Jar' if state == 'jarshelf_9' else 'Empty recess',
                              [(col-16)/32,NEAR+depth,(26-row)/16],
                              [(col-11)/32,NEAR+.17,(30-row)/16],
                              '#FFFFFF',surface=ink,surfaceAxis='XZ'))
    paint('Shelf lips',(4,14,23,30),advance=.17)
    assert not field.any()
    return parts


def author(check):
    pool = FixtureSurfaces('JarShelves',36864,53247,check,reuse_crops=True)
    src = Sources()
    poses = {state:dict(frames=[dict(parts=cabinet(pool,state,src.frame(RSI,state)))],delays=[1])
             for state in STATES}
    model = dict(type='cmu3DModel',id='CMU3DMapJarShelves',label='Laboratory jar shelves',status='draft',
                 sourcePrototypes=['RMCResearchThingies'],referencePrototype='RMCResearchThingies',
                 referenceRsi=RSI,referenceState=STATES[0],sourceDirections=1,sourceSpriteOffset='0,0',
                 sourceSpriteRotates=True,useEntityRotation=True,parts=poses[STATES[0]]['frames'][0]['parts'],
                 spriteStates=poses,description='See SOURCES_MAP_JARSHELVES.md.')
    pool.finish()
    export_batch(MODEL,'author_map_jarshelves.py',[model],check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
