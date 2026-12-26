"""Build construction frames and the damaged machine chassis from the stock RSI views."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly, verify_front_projection
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_machine_frames.yml'
CM_PARTS = '_RMC14/Structures/Machines/parts.rsi'
PARTS = 'Structures/Machines/parts.rsi'
FAMILIES = [('RMCComputerFrameUnfinished', CM_PARTS, ['0'], 1),
            ('CMMachineFrameDestroyed', PARTS, ['destroyed'], 1),
            ('ComputerFrame', PARTS, ['0','1','2','3','4'], 4)]


def profiles(proto, image, direction):
    y,x = np.indices((32,32))
    left,top,right,bottom = image.getbbox()
    if proto == 'RMCComputerFrameUnfinished':
        return [('Rear casing', y < 5, .025,.25),
                ('Outer stile cap', (x == right-1) & (y == 5),-.236,.25),
                ('Cabinet stiles',(x <= 8) | (x >= 23),-.236,.25),
                ('Monitor recess',y < 15,-.132,.23), ('Keyboard shelf',y < 20,-.245,.20),
                ('Open electronics bay',y < 25,-.167,.195), ('Lower harness',y >= 25,-.11,.095)]
    if proto == 'CMMachineFrameDestroyed':
        return [('Bent upper rail', y < 13,-.09,.12),
                ('Split side posts',(x<=6)|(x>=25),-.20,.22),
                ('Twisted crossbar', y < 16,-.22,.16),
                ('Exposed hardware', y < 24,-.135,.20),
                ('Torn base',y >= 24,-.24,.23)]
    if direction in (2,3):
        return [('Upper cover',y <= top+5,-.18,.16),
                ('Side rail',(x < left+4)|(x >= right-4),-.192,.18),
                ('Side panel',y < bottom-6,-.16,.18), ('Base bracket',y >= bottom-6,-.12,.14)]
    return [('Casing rails',(x < left+3)|(x >= right-3),-.20,.24),
            ('Top cover',y < top+5,-.168,.24), ('Front shelf',y >= bottom-5,-.22,.21),
            ('Equipment bay' if direction == 0 else 'Rear panel', y >= top,-.15,.22)]


def models(pool):
    source = Sources()
    for prototype, rsi, states, count in FAMILIES:
        suffixes = ['South','North','East','West'] if count == 4 else ['']
        ids = ['CMU3DMap'+prototype+suffix for suffix in suffixes]
        label = {'RMCComputerFrameUnfinished':'Unfinished computer frame',
                 'CMMachineFrameDestroyed':'Destroyed machine frame','ComputerFrame':'Computer frame'}[prototype]
        for direction, mid in enumerate(ids):
            poses = {}
            for state in states:
                image = source.frame(rsi,state,direction)
                parts = assembly(pool,image,prototype+suffixes[direction]+'State'+state,state,direction,
                                 profiles=profiles(prototype,image,direction),pixels_per_tile=32)
                if prototype == 'RMCComputerFrameUnfinished':
                    # The east stile meets the Sorokyne handhold at z=.840.
                    # Relieve only its outermost cap pixel, keeping the face,
                    # base and the rest of the casing at source scale.
                    for piece in parts:
                        if piece['label'] in ('Outer stile cap','Outer stile cap face'):
                            piece['max'][2] = .838
                    verify_front_projection(pool,parts,image,32,prototype)
                poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
            model = dict(type='cmu3DModel', id=mid, label=(label+' '+suffixes[direction].lower()).rstrip(), status='draft',
                         sourcePrototypes=[prototype] if direction == 0 else [], referencePrototype=prototype,
                         referenceRsi=rsi, referenceState=states[0], sourceDirections=count,
                         sourceSpriteOffset='0,0', sourceSpriteRotates=True,
                         parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
                         description='Source construction frame. See SOURCES_MAP_MACHINE_FRAMES.md.')
            if prototype != 'RMCComputerFrameUnfinished':
                model['useEntityRotation'] = True
            if count == 4:
                model.update(referenceDirection=direction, directionalModels=ids, yawOffset=RSI_YAW_OFFSET[direction])
            yield model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('MachineFrames',48300,48499,check,reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_machine_frames.py',entries,check)
