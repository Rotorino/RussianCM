"""Build the Maid air scrubbers and Straw air pumps from the atmos machinery RSI."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import ATMOS, assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_portable_atmos_machines.yml'
FAMILIES = {'RMCAirScrubberPortable':'pscrubber','RMCAirScrubberStationary':'scrubber',
            'RMCAirPumpPortable':'psiphon'}


def profiles(machine):
    y,x = np.indices((32,32))
    left,top,right,bottom = {'pscrubber':(5,8,26,29),'scrubber':(5,3,26,31),
                             'psiphon':(4,3,25,31)}[machine]
    portable = machine.startswith('p')
    back = .235 if portable else .285
    face = -.23 if portable else -.26
    casing = [('Side pipe',x>right,-.035,.065),
              ('Casters' if portable else 'Mounting feet',y>=bottom-2,-.16,.16),
              ('Upper cover',y<top+5,face+.025,back),
              ('Cabinet rails',(x<=left+1)|(x>=right-1),face-.012,back)]
    if 'scrubber' in machine:
        fan = (((x-20)**2+(y-20)**2 <= 19) if portable else
               ((x-10)**2+(y-18)**2 <= 20)|((x-21)**2+(y-18)**2 <= 20))
        casing.append(('Intake grille',fan,face-.014,back))
    else:
        casing.append(('Pump manifold',(x>left+5)&(x<right-3)&(y>=top+10)&(y<bottom-6),face-.008,back))
    casing.extend([('Service panel',(x<left+9)&(y>=bottom-8),face-.006,back),
                   ('Steel cabinet',y>=0,face,back)])
    if machine == 'scrubber':
        # The bolted feet occupy the southern edge of the tile in the source.
        # Keep the full cabinet depth forward of the reinforced wall behind it.
        return [(label, mask, near-.22, far-.22) for label, mask, near, far in casing]
    return casing


def models(pool):
    source = Sources()
    for proto,machine in FAMILIES.items():
        poses = {}
        for mode in (0,1):
            state = machine+'_'+str(mode)
            source.frame(ATMOS,state)
            meta = next(s for s in source.metadata[ATMOS]['states'] if s['name']==state)
            delays = meta.get('delays',[[1]])[0]
            frames = []
            for i in range(len(delays)):
                image = source.frame(ATMOS,state,frame=i)
                parts = assembly(pool,image,machine.title()+str(mode)+'F'+str(i),state,0,
                                 profiles=profiles(machine),pixels_per_tile=32)
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames,delays=delays)
        idle = machine+'_0'
        yield dict(type='cmu3DModel',id='CMU3DMap'+proto,status='draft',label=proto.removeprefix('RMC'),
                   sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=ATMOS,referenceState=idle,
                   sourceDirections=1,sourceSpriteOffset='0,0',parts=poses[idle]['frames'][0]['parts'],
                   spriteStates=poses,description='Source machinery and motor frames. See SOURCES_MAP_PORTABLE_ATMOS_MACHINES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('AirScrubbers',47500,47899,check,reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_portable_atmos_machines.py',entries,check)
