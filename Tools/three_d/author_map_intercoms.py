"""Rebuild the wall intercom from its grille, recessed display and three lit layers."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE/'cmu_map_intercoms.yml'
RSI = '_RMC14/Structures/Wallmounts/intercom.rsi'
REFS = ['AUColonyIntercom'] + ['CMIntercom'+suffix for suffix in
        ('Engineering','Colony','All','Common','Alpha','Bravo','Charlie','Command','Delta')]


def intercom(pool):
    source = Sources()
    base = source.frame(RSI,'intercom-p')
    y,x = np.indices((32,32))
    profiles = [('Mounting rim',(x==8)|(x==22)|(y==6)|(y==23),-.565,-.478),
                ('Upper trim',y<8,-.602,-.505),('Speaker housing',y<10,-.617,-.505),
                ('Speaker recess',y==10,-.587,-.505),('Speaker lip',y==11,-.625,-.505),
                ('Side stiles',(x==9)|(x==21),-.62,-.505),('Display',y<19,-.595,-.505),
                ('Indicator wells',x>=19,-.60,-.505),('Microphone grille',(x%2==0)&(y!=21),-.625,-.505),
                ('Lower enclosure',y>=19,-.603,-.505)]
    case = assembly(pool,base,'Intercom','intercom-p',0,profiles=profiles,pixels_per_tile=32)
    for p in case:
        for corner in ('min','max'):
            p[corner][2] += 1.29
    states = {'intercom-p':dict(frames=[dict(parts=case)],delays=[1])}
    for state in ('intercom','broadcasting','speaker'):
        metadata = next(s for s in source.metadata[RSI]['states'] if s['name']==state)
        delays = metadata.get('delays',[[1]])[0]
        frames = []
        for i in range(len(delays)):
            overlay = source.frame(RSI,state,frame=i)
            rect = overlay.getbbox()
            l,t,r,b = rect
            assert rect=={'intercom':(10,12,21,19),'broadcasting':(19,22,21,23),'speaker':(19,20,21,21)}[state]
            surface = pool.crop(state.title()+str(i),overlay,rect)
            front = -.598 if state=='intercom' else -.604
            lens = part(state,[(l-16)/32,front,1.29+(24-b)/32],[(r-16)/32,front+.001,1.29+(24-t)/32],
                        '#FFFFFF',surface=surface,surfaceAxis='XZ',unshaded=True)
            with Image.open(pool.textures/(surface+'.png')) as finish:
                actual = base.copy()
                actual.alpha_composite(finish,(l,t))
            assert actual.tobytes()==Image.alpha_composite(base,overlay).tobytes()
            frames.append(dict(parts=[*case,lens]))
        states[state] = dict(frames=frames,delays=delays)
    return dict(type='cmu3DModel',id='CMU3DWallIntercom',label='Wall intercom',status='draft',sourcePrototypes=REFS,
                referencePrototype=REFS[0],referenceRsi=RSI,referenceState='intercom',sourceDirections=1,
                sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,wallMounted=True,
                parts=states['intercom']['frames'][0]['parts'],spriteStates=states,
                description='Independent power, transmit and receive indicators. See SOURCES_MAP_INTERCOMS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('Intercoms',41670,41719,check)
    model=intercom(pool)
    pool.finish()
    export_batch(MODEL,'author_map_intercoms.py',[model],check)
