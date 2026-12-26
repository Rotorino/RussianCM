"""Author the AS-1 intake and its separately visible four-way pipe."""
import argparse
import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE/'cmu_map_air_scrubbers.yml'
RSI = '_RMC14/Structures/Piping/Atmospherics/vent_scrubber.rsi'
PREFIX = 'CMU3DMapAirScrubber'
REFS = ['CMVentScrubber','CMVentScrubberAlt1','CMVentScrubberAlt2']


def equipment(pool,sources):
    y,x = np.indices((32,32))
    def housing(state,index=0):
        pixels = np.asarray(sources.frame(RSI,state,frame=index))
        group = np.ones((32,32),int)
        group[(x>=11)&(x<=20)&(y>=10)&(y<=19)] = 2
        group[(group==2)&np.isin(y,[12,15,18])] = 3
        group[(y>=21)&(x>=14)&(x<=17)] = 4
        if state=='welded':
            diff=np.any(pixels!=np.asarray(sources.frame(RSI,'off')),axis=2)
            group[diff] = 5
        parts=cable_relief(pool,state.title()+str(index),pixels,group,[
            ('Cast housing',.133),('Intake well',.108),('Grille bars',.155),
            ('Service fastener',.141),('Weld bead',.17)])
        verify_top_projection(pool,parts,pixels,state)
        return parts

    poses={}
    for state in ('off','on','in'):
        count=1 if state=='off' else 4
        poses[state]=dict(frames=[dict(parts=housing(state,i)) for i in range(count)],
                          delays=[1] if count==1 else [.1]*count)
    base=dict(type='cmu3DModel',label='AS-1 air scrubber',status='draft',referencePrototype=REFS[0],
              referenceRsi=RSI,referenceState='off',sourceDirections=1,sourcePrototypes=REFS,
              description='Floor intake with a separately exposed pipe. See SOURCES_MAP_AIR_SCRUBBERS.md.')
    yield dict(base,id=PREFIX,parts=poses['off']['frames'][0]['parts'],sourceSpriteOffset='0,0',
               useEntityRotation=True,sourceSpriteRotates=True,spriteStates=poses)
    welded=sources.frame(RSI,'welded')
    assert all(np.array_equal(welded,sources.frame(RSI,'welded',d)) for d in range(1,4))
    yield dict(base,id=PREFIX+'Welded',label='AS-1 welded intake',referenceState='welded',
               sourcePrototypes=[],sourceDirections=4,referenceDirection=0,parts=housing('welded'))
    for layer,suffix in enumerate(('', '_alt1','_alt2')):
        rsi='Structures/Piping/Atmospherics/pipe'+suffix+'.rsi'
        variants={}
        for direction in range(4):
            pixels=np.asarray(sources.frame(rsi,'pipeFourway',direction))
            if pixels.tobytes() in variants:
                continue
            name=f'Pipe{layer}Dir{direction}'
            variants[pixels.tobytes()]=name
            mask=pixels[:,:,3]>0
            # Follow the two pipe axes at their source layer's own pixel offset.
            cx=np.flatnonzero(mask[0]).mean()
            cy=np.flatnonzero(mask[:,0]).mean()
            group=np.ones((32,32),int)
            group[(abs(x-cx)<1.1)|(abs(y-cy)<1.1)]=2
            parts=cable_relief(pool,name,pixels,group,[('Connector sides',.041),('Connector crown',.056)])
            verify_top_projection(pool,parts,pixels,name)
            yield dict(base,id=PREFIX+name,label='AS-1 four-way connector '+name,sourcePrototypes=[],
                       referenceRsi=rsi,referenceState='pipeFourway',sourceDirections=4,
                       referenceDirection=direction,parts=parts)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('AirScrubber',42460,42549,check)
    models=list(equipment(pool,Sources()))
    pool.finish()
    export_batch(MODEL,'author_map_air_scrubbers.py',models,check)
