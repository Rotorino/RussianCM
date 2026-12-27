"""Build the CM wall dispenser housing and the actual NanoMed indicator prints."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_nanomed.yml'
RSI = '_RMC14/Structures/Machines/VendingMachines/nanomed.rsi'


def dispenser(pool):
    source = Sources()
    casing = source.frame(RSI,'off')
    y,x = np.indices((32,32))
    profiles = [
        ('Header cap', y < 9, -.61, -.501),
        ('Header slot', y == 9, -.56, -.501),
        ('Light box', y <= 11, -.605, -.501),
        ('Right control rail', x >= 21, -.605, -.501),
        ('Left stile', x <= 11, -.605, -.501),
        ('Bottom sill', y >= 21, -.615, -.501),
        ('Cross panel', y >= 12, -.59, -.501),
    ]
    base = assembly(pool,casing,'NanoMed','off',0,profiles=profiles,pixels_per_tile=26)
    for box in base:
        for corner in ('min','max'):
            box[corner][2] += 1
    states = {'off':dict(frames=[dict(parts=base)],delays=[1])}
    for state in ('normal-unshaded','eject-unshaded','deny-unshaded'):
        meta = next(s for s in source.metadata[RSI]['states'] if s['name'] == state)
        delays = meta.get('delays',[[1]])[0]
        frames = []
        for i in range(len(delays)):
            lamp = source.frame(RSI,state,frame=i)
            l,t,r,b = lamp.getbbox()
            assert l >= 21 and 12 <= t < b <= 21
            ink = pool.crop(state.split('-')[0].title()+str(i),lamp,(l,t,r,b))
            indicator = part('Indicator lights',[(l-16)/32,-.608,1+(23-b)/26],
                             [(r-16)/32,-.606,1+(23-t)/26],'#FFFFFF',surface=ink,surfaceAxis='XZ')
            with Image.open(pool.textures/(ink+'.png')) as crop:
                projected = casing.copy()
                projected.alpha_composite(crop,(l,t))
            assert projected.tobytes() == Image.alpha_composite(casing,lamp).tobytes()
            frames.append(dict(parts=[*base,indicator]))
        states[state] = dict(frames=frames,delays=delays)
    normal = 'normal-unshaded'
    return dict(type='cmu3DModel',id='CMU3DMapNanoMed',label='NanoMed dispenser',status='draft',
                sourcePrototypes=['RMCNanoMed','RMCNanoMedLimited'],referencePrototype='RMCNanoMed',referenceRsi=RSI,
                referenceState=normal,sourceDirections=1,sourceSpriteOffset='0,0',useEntityRotation=True,
                sourceSpriteRotates=True,wallMounted=True,parts=states[normal]['frames'][0]['parts'],spriteStates=states,
                description='Recessed medical dispenser and right indicator rail. See SOURCES_MAP_NANOMED.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('NanoMed',40880,40909,check)
    model = dispenser(pool)
    pool.finish()
    export_batch(MODEL,'author_map_nanomed.py',[model],check)
