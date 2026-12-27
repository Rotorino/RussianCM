"""Author telecommunications equipment with its original powered overlays."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces
from telecom_states import TELECOM

MODEL = bm.WORLD_SOURCE / 'cmu_map_telecom_equipment.yml'


def profiles(name):
    y,x = np.indices((32,32))
    if name in ('OSServerBox','Hub'):
        return [('Uprights',(x<9)|(x>=23),-.33,.34),('Top enclosure',y<9,-.30,.34),
                ('Bay dividers',(y>=9)&((y-9)%4==0),-.315,.31),
                ('Drive bays',y<24,-.277,.28),('Lower enclosure',y>=24,-.297,.32)]
    if name == 'BlackBox':
        return [('Retaining bands',((x>=4)&(x<=7))|((x>=11)&(x<=14)),-.322,.32),
                ('Recorder cover',x<17,-.30,.30),('Latch',(x>=21)&(x<=24)&(y>=18)&(y<=24),-.32,-.21),
                ('Access cover',x>=17,-.267,.30)]
    if name == 'SensorComputer3':
        return [('Monitor hood',y<8,-.32,.36),('Display bezel',(y<18)&((x<4)|(x>=28)),-.306,.31),
                ('Twin displays',y<18,-.26,.30),('Console face',y<24,-.41,.33),
                ('Lower plinth',y>=24,-.355,.32)]
    rim = np.abs(x-15.5)
    return [('Upper crown',y<3,-.12,.12),('Dish shoulders',(y<16)&(rim>11),-.19,.19),
            ('Dish rim',(y>=12)&(y<17),-.38,.36),('Dish body',y<16,-.31,.32),
            ('Receiver neck',y<20,-.20,.22),('Console controls',(y>=22)&(y<28)&(rim<11),-.38,.28),
            ('Equipment base',y>=17,-.34,.32)]


def models(pool):
    source = Sources()
    for name,(rsi,off,on) in TELECOM.items():
        base = source.frame(rsi,off)
        poses = {}
        for state in (off,on) if on else (off,):
            meta = next(s for s in source.metadata[rsi]['states'] if s['name']==state)
            delays = meta.get('delays',[[1]])[0]
            frames = []
            for index in range(len(delays)):
                image = base if state==off else Image.alpha_composite(base,source.frame(rsi,state,frame=index))
                parts = assembly(pool,image,name+state.replace('_','')+str(index),state,0,profiles=profiles(name),
                                 pixels_per_tile=23 if name in ('Broadcaster','Relay','BlackBox') else 19)
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames,delays=delays)
        proto = 'RMCTelecom'+name
        refs = [proto]
        if name in ('Broadcaster','Relay','BlackBox'):
            refs.append(proto+'DD')
        yield dict(type='cmu3DModel',id='CMU3DMapTelecom'+name,label='Telecom '+name,status='draft',
                   referencePrototype=proto,sourcePrototypes=refs,referenceRsi=rsi,referenceState=off,
                   sourceSpriteRotates=True,useEntityRotation=True,sourceDirections=1,sourceSpriteOffset='0,0',
                   parts=poses[off]['frames'][0]['parts'],spriteStates=poses,
                   description='See SOURCES_MAP_TELECOM_EQUIPMENT.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('TelecomEquipment',40210,40419,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_telecom_equipment.py',entries,check)
