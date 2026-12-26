"""Colony processor shell, steel hopper, feed teeth and indicator panel."""
from copy import deepcopy
import argparse

import build_models as bm
from author_map_ceramics import panels
from author_map_tills import runs
from author_redux_coverage import Sources,part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_producepress.yml'
ART = 'CMU14/Structures/colony_processor.rsi'
OWNERS = ['AUSubmissionPointBase','AUSalvageSubmissionPoint','AUSubmissionPointCrop']


def geometry(image):
    # Separate the throat and the projecting lip from the surrounding metal.
    for l,t,r,b,c in runs(image.crop((0,0,32,14))):
        if t < 7:
            name,front = 'Upper rail', -.295
        elif t >= 13:
            name,front = 'Feed lip', -.185
        elif l>=7 and r<=24:
            name,front = 'Recessed chute', .205 if t>=11 else .175
        else:
            name,front = 'Raised cheek', -.145
        top = (30-t)/18
        if t==5:
            # The rear return is slightly proud of the steel cover.
            yield part('Rear return',[(l-16)/32,.055,top-.0155],[(r-16)/32,.3,top],
                       '#%02X%02X%02X'%c[:3])
            top -= .0155
        yield part(name,[(l-16)/32,front,(30-b)/18],[(r-16)/32,.3,top],'#%02X%02X%02X'%c[:3])

    # Two shallow ribs on the cover brace the edge of the intake.
    cover = 25/18-.0155
    for x in (-.15045,.1192):
        yield part('Cover rib',[x,-.211,cover],[x+.03125,-.16,cover+.00222],'#474643')

    # Different rows carry the long comb, control shelf, and recessed motor.
    lower = image.copy()
    lower.paste((0,0,0,0),(0,0,32,14))
    for l,t,r,b,c,raised in panels(lower):
        if t<22:
            name,front,rear = 'Intake',-.36,.3
        else:
            name,front,rear = 'Steel cabinet',-.31,.255
        if raised:
            name += ' inlay'
            front,rear = front-(.025 if t==14 and b>=17 else .004),front
        yield part(name,[(l-16)/32,front,(30-b)/18],[(r-16)/32,rear,(30-t)/18],'#%02X%02X%02X'%c[:3])


def models():
    src = Sources()
    image = src.frame(ART,'icon')
    visible = image.copy()
    for state in ('unlit','inserting','panel'):
        visible.alpha_composite(src.frame(ART,state,0))
    assert image.tobytes()==visible.tobytes()
    parts = list(geometry(visible))
    assert len(parts)<=128
    yield dict(type='cmu3DModel',id='CMU3DMapProduceProcessor',status='draft',label='Colony submission processor',
               sourcePrototypes=OWNERS,referencePrototype=OWNERS[0],referenceRsi=ART,
               referenceState='icon',sourceDirections=1,referenceDirection=0,
               sourceSpriteOffset='0,0',useEntityRotation=True,sourceSpriteRotates=True,placement='floor',
               spriteStates={'icon':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},parts=parts,
               description='See SOURCES_MAP_PRODUCEPRESS.md.')


def author(check):
    export_batch(MODEL,'author_map_producepress.py',list(models()),check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
