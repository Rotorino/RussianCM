"""Build the universal recorder's door, tape well, playback controls and cassette."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL=bm.WORLD_SOURCE/'cmu_map_recorders.yml'
RSI='_RMC14/Objects/Devices/cassette_player.rsi'
RECORDER_STATES=('taperecorder_idle','taperecorder_empty','taperecorder_recording','taperecorder_playing')
TAPE_STATES=('cassette_regulation','cassette_flip','ribbon_overlay')


def build(pool,state,pixels,frame,tape_mask):
    y,x=np.indices((32,32))
    field=np.ones((32,32),int)
    if state=='ribbon_overlay':
        field[tape_mask]=2
        sections=[('Loose ribbon',.006),('Ribbon over cassette',.056)]
    elif state.startswith('cassette'):
        sections=[('Cassette shell',.047),('Tape window',.038),('Raised guide edge',.053)]
        field[(y>=15)&(y<=17)&(x>=11)&(x<=20)]=2
        field[y>=19]=3
    else:
        sections=[('Recorder case',.118),('Transport keys',.145),('Tape cover',.131),
                  ('Exposed tape well',.071),('Hinged open cover',.033),('Reel windows',.126)]
        field[x<9]=2
        field[(x>=11)&(x<20)&(y>=11)&(y<24)]=4 if state=='taperecorder_empty' else 3
        if state=='taperecorder_empty':
            field[x>=22]=5
        else:
            field[(x>=13)&(x<18)&(((y>=13)&(y<=15))|((y>=19)&(y<=21)))]=6
    key=state.title().replace('_','')+str(frame)
    parts=cable_relief(pool,key,pixels,field,sections)
    if state=='ribbon_overlay':
        for p in parts:
            if p['label']=='Ribbon over cassette':
                p['min'][2]=.053
    verify_top_projection(pool,parts,pixels,key)
    return parts


def models(pool):
    source=Sources()
    tape=np.asarray(source.frame(RSI,TAPE_STATES[0]))[:,:,3]>0
    for name,refs,states in [('UniversalRecorder',['RMCUniversalRecorder','RMCUniversalRecorderEmpty'],RECORDER_STATES),
                             ('RegulationTape',['RMCUniversalRecorderTape'],TAPE_STATES)]:
        poses={}
        for state in states:
            meta=next(s for s in source.metadata[RSI]['states'] if s['name']==state)
            delays=meta.get('delays',[[1]])[0]
            frames=[dict(parts=build(pool,state,np.asarray(source.frame(RSI,state,frame=i)),i,tape)) for i in range(len(delays))]
            poses[state]=dict(frames=frames,delays=delays)
        if name=='RegulationTape':
            strands=poses['ribbon_overlay']['frames'][0]['parts']
            art=source.frame(RSI,'ribbon_overlay')
            for side in TAPE_STATES[:2]:
                case=poses[side]['frames'][0]['parts']
                verify_top_projection(pool,[*case,*strands],np.asarray(Image.alpha_composite(source.frame(RSI,side),art)),side)
        yield dict(type='cmu3DModel',id='CMU3DMap'+name,label='Universal recorder' if name=='UniversalRecorder' else 'Regulation tape',status='draft',
                   sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=RSI,referenceState=states[0],
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                   parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
                   description='Recorder controls, reels and tape path. See SOURCES_MAP_RECORDERS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('Recorders',42180,42379,check)
    records=list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_recorders.py',records,check)
