"""Vents with source-direction housings and independently visible unary pipes."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE/'cmu_map_unary_vents.yml'
VENT = 'Structures/Piping/Atmospherics/vent.rsi'
PIPE = 'Structures/Piping/Atmospherics/pipe.rsi'
PASSIVE = ['GasPassiveVent','CMUPassiveVent']
PUMP = ['GasVentPump']
DIRECTIONS = ('South','North','East','West')


def author(check):
    pool = FixtureSurfaces('UnaryVent',49798,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    y,x = np.indices((32,32))
    well = (x>=10)&(x<=20)&(y>=10)&(y<=20)
    for d,direction in enumerate(DIRECTIONS):
        cover = np.asarray(src.frame(VENT,'vent_passive',d))[:,:,3]
        for name,owners,states in (
            ('Passive',PASSIVE,['vent_passive']),
            ('Pump',PUMP,['vent_off','vent_in','vent_out','vent_lockout','vent_welded'])):
            ids = ['CMU3DMapUnaryVent'+name+t for t in DIRECTIONS]
            poses = {}
            for state in states:
                meta = next(v for v in src.metadata[VENT]['states'] if v['name']==state)
                delays = meta.get('delays',[[1]]*4)[d]
                frames = []
                for i in range(len(delays)):
                    pixels = np.asarray(src.frame(VENT,state,d,i))
                    assert np.array_equal(pixels[:,:,3],cover), (state,d,i)
                    group = np.select([well & (y%3==0),well,(x==6)|(x==24)|(y==6)|(y==24)],
                                      [1,2,3],4)
                    tag = direction+state.replace('_','')+'Frame'+str(i)
                    parts = cable_relief(pool,tag,pixels,group,[
                        ('Grille vane',.079),('Intake well',.061),('Frame edge',.052),('Housing',.073)])
                    verify_top_projection(pool,parts,pixels,tag)
                    frames.append(dict(parts=parts))
                poses[state] = dict(frames=frames,delays=delays)
            entries.append(dict(type='cmu3DModel',id=ids[d],label=name+' vent '+direction,status='draft',
                referencePrototype=owners[0],sourcePrototypes=owners if d==0 else [],referenceRsi=VENT,
                referenceState=states[0],sourceDirections=4,referenceDirection=d,directionalModels=ids,
                useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[d],sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
                description='Visible floor grille. See SOURCES_MAP_UNARY_VENTS.md.'))
        pixels = np.array(src.frame(PIPE,'pipeUnaryConnectors',d))
        # The housing covers the end of the pipe in every intake state.
        pixels[cover!=0] = 0
        group = np.where(abs((x if d<2 else y)-15)<=1,2,1)
        parts = cable_relief(pool,direction+'Connector',pixels,group,[('Pipe side',.041),('Pipe crown',.056)])
        verify_top_projection(pool,parts,pixels,direction)
        entries.append(dict(type='cmu3DModel',id='CMU3DMapAirScrubberUnaryDir'+str(d),
            label='Unary vent connector '+direction,status='draft',referencePrototype=PASSIVE[0],
            sourcePrototypes=[],referenceRsi=PIPE,referenceState='pipeUnaryConnectors',
            sourceDirections=4,referenceDirection=d,parts=parts,
            description='Pipe under the grille. See SOURCES_MAP_UNARY_VENTS.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_unary_vents.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
