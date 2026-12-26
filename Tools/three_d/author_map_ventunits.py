# CMU14
"""Wide Hybrisa floor machinery, animated status lamps and recessed air intakes."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

ART='_RMC14/Structures/hybrisa_machine_props.rsi'
OWNER='RMCMachinePropBig4'
PREFIX='CMU3DMapVentUnit'
MODEL=bm.WORLD_SOURCE/'cmu_map_ventunits.yml'
STATE='buildingventbig4'
EDGES=(10,16,22,27,32,38,44,50,55)


def geometry(image,i):
    left,right=EDGES[i:i+2]
    for top,bottom in ((28,38),(38,42),(42,51),(51,55),(55,64)):
        for l,t,r,b,c in runs(image.crop((left,top,right,bottom)),left,top):
            # The fixture spans 0..1 around the shifted sprite pivot.
            label='Enclosure'
            reach=.245
            if top==42 and (16<=left<27 or 38<=left<50):
                label='Intake'
                reach=.165 if max(c[:3])<45 else .22
            elif top==55:
                label='Plinth'
                reach=.267
            elif left>=50:
                label='Coupling'
                reach=.18
            elif top==28 and left>=32:
                label='Instrument'
                reach=.231
            yield part(f'{label} {l}.{t}',[(l-16)/32,-reach,-.01 if b==64 else (64-b)/32],
                       [(r-16)/32,.245,(64-t)/32],'#'+bytes(c).hex().upper())


def models():
    src=Sources()
    src.frame(ART,STATE)
    timings={m['name']:m.get('delays',[[1]])[0] for m in src.metadata[ART]['states']}
    for i in range(len(EDGES)-1):
        poses={}
        for k in (STATE,STATE+'_off'):
            delays=timings[k]
            poses[k]=dict(frames=[dict(parts=list(geometry(src.frame(ART,k,0,j),i))) for j in range(len(delays))],
                          delays=delays)
        yield dict(type='cmu3DModel',id=PREFIX+str(i),label='Wide ventilation unit '+str(i),status='draft',
                   sourcePrototypes=[OWNER] if i==0 else [],referencePrototype=OWNER,
                   referenceRsi=ART,referenceState=STATE,sourceDirections=1,referenceDirection=0,
                   sourceSpriteOffset='0.5,0.5',placement='floor',parts=deepcopy(poses[STATE]['frames'][0]['parts']),
                   spriteStates=poses,description='See SOURCES_MAP_VENTUNITS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_ventunits.py',list(models()),parser.parse_args().check)
