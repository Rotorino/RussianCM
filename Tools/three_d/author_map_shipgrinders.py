"""Large kitchen grinder with its removable beaker."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_shipgrinders.yml'
COLONY='Structures/Machines/grinder.rsi'
LARGE='KitchenReagentGrinderBeakerLarge'
PREFIX='CMU3DMapShipGrinder'
OFFSET='0.0,0.4'


def geometry(image):
    base = image.getbbox()[3]
    bands = [(0,14,.154,'Motor'), (14,25,.116,'Dispenser'), (25,32,.18,'Tray')]
    for top,bottom,depth,label in bands:
        for x,y,a,b,c in runs(image.crop((0,top,32,bottom)),0,top):
            yield part(f'{label} {x}.{y}',[(x-16)/32,-depth,(base-b)/32],
                       [(a-16)/32,depth,(base-y)/32],'#'+bytes(c).hex().upper())


def models():
    src=Sources()
    states=('grinder_empty','grinder_beaker_attached')
    src.frame(COLONY,states[0])
    delays={s['name']:s.get('delays',[[1]])[0] for s in src.metadata[COLONY]['states']}
    poses={}
    for state in states:
        frames=[dict(parts=list(geometry(src.frame(COLONY,state,0,j)))) for j in range(len(delays[state]))]
        poses[state]=dict(frames=frames,delays=list(delays[state]))
    yield dict(type='cmu3DModel',id=PREFIX+'Large',status='draft',
               label='Kitchen grinder Large',sourcePrototypes=[LARGE],
               referencePrototype=LARGE,referenceRsi=COLONY,referenceState=states[0],sourceDirections=1,
               referenceDirection=0,sourceSpriteOffset=OFFSET,sourceSpriteRotates=True,
               useEntityRotation=True,sourcePinnedFacing=False,placement='surface',
               parts=deepcopy(poses[states[0]]['frames'][0]['parts']),spriteStates=poses,
               description='See SOURCES_MAP_SHIPGRINDERS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_shipgrinders.py',list(models()),parser.parse_args().check)
