"""Rebuild the AV-1 intake from its four directional operating poses."""
import argparse
import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces,cable_relief,verify_top_projection

MODEL=bm.WORLD_SOURCE/'cmu_map_vent_pumps.yml'
RSI='_RMC14/Structures/Piping/Atmospherics/vent_pump.rsi'
IDS=['CMU3DFloorVentPump'+suffix for suffix in ('','North','East','West')]


def pumps(pool):
    src=Sources()
    y,x=np.indices((32,32))
    poses={}
    for state in ('off','on','in','welded'):
        count=4 if state in ('on','in') else 1
        frames=[]
        for i in range(count):
            pixels=np.asarray(src.frame(RSI,state,0,i))
            assert all(np.array_equal(pixels,np.asarray(src.frame(RSI,state,d,i))) for d in (1,2,3))
            group=np.ones((32,32),int)
            well=(x>=10)&(x<=21)&(y>=10)&(y<=19)
            group[well]=2
            group[well & np.isin(y,[12,15,18])]=3
            group[(y>=21)&(x>=14)&(x<=17)]=4
            if state=='welded':
                group[np.any(pixels!=np.asarray(src.frame(RSI,'off')),axis=2)]=5
            parts=cable_relief(pool,state.title()+str(i),pixels,group,[
                ('Cast flange',.076),('Recessed throat',.061),('Discharge louvres',.096),
                ('Service fastener',.085),('Weld bead',.107)])
            verify_top_projection(pool,parts,pixels,state)
            frames.append(dict(parts=parts))
        poses[state]=dict(frames=frames,delays=[.1]*count if count>1 else [1])
    for d,uid in enumerate(IDS):
        yield dict(type='cmu3DModel',id=uid,label='AV-1 floor vent '+('south','north','east','west')[d],
                   status='draft',referencePrototype='CMVentPump',sourcePrototypes=['CMVentPump','CMVentPumpAlt1','CMVentPumpAlt2'] if d==0 else [],
                   referenceRsi=RSI,referenceState='off',sourceDirections=4,referenceDirection=d,directionalModels=IDS,
                   useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[d],sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   parts=poses['off']['frames'][0]['parts'],spriteStates=poses,
                   description='AV-1 floor vent with independently exposed pipe. See SOURCES_MAP_AIR_SCRUBBERS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('VentPump',42550,42619,check)
    models=list(pumps(pool))
    pool.finish()
    export_batch(MODEL,'author_map_vent_pumps.py',models,check)
