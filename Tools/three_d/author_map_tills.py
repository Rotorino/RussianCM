# CMU14 - unpowered registers and hand weights.
"""Novaris till with a separately projected drawer and stock storage layers."""
import argparse
from collections import defaultdict
from copy import deepcopy

from PIL import Image

import build_models as bm
from author_colony_glazing import color_blocks
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'cmu_map_tills.yml'
OWNER = 'RMCCashRegisterOff'
ART = '_RMC14/Structures/Machines/computer.rsi'
BASE = 'register_off'
IDS = ['CMU3DMapTill'+facing for facing in ('South','North','East','West')]


def runs(image, left=0, top=0):
    """Choose the shorter exact run list per color, without palette quantization."""
    rows, cols = defaultdict(list), defaultdict(list)
    for l,t,r,b,c in color_blocks(image):
        rows[c].append((l,t,r,b))
    for t,l,b,r,c in color_blocks(image.transpose(Image.Transpose.TRANSPOSE)):
        cols[c].append((l,t,r,b))
    return [(l+left,t+top,r+left,b+top,c) for c in rows for l,t,r,b in min(rows[c],cols[c],key=len)]


def geometry(image, direction, opened):
    bottom = image.getbbox()[3]
    assert set(image.getchannel('A').tobytes()) == {0,255}
    if direction == 0:
        blocks = []
        for y,end in ((0,15),(15,19),(19,bottom)):
            blocks.extend(runs(image.crop((0,y,32,end)),top=y))
    else:
        blocks = runs(image)
        if len(blocks)>128:
            # Split the profile at an existing column boundary to preserve
            # individual drawer highlights within the world model part limit.
            blocks = min((runs(image.crop((0,0,x,32)))+runs(image.crop((x,0,32,32)),left=x)
                          for x in range(1,32)), key=len)
    # The south elevation leaves the underside hidden. Two narrow pads
    # support it across the measured steel-table seams on Solaris Ridge.
    if direction == 0:
        for label, y in [('Front', -.155), ('Rear', .145)]:
            yield part(label+' foot', [-.19,y-.015,0], [.19,y+.015,.005], '#141414')

    def height(row):
        if direction == 0 and row == bottom:
            return .005
        if not direction and opened and row>19:
            return (26-row)*4/7/32
        return ((23 if not direction else bottom)-row)/32
    for l,t,r,b,c in blocks:
        rear = .25
        if direction == 0:
            if t >= 19:
                label, front = 'Till drawer', -.394 if opened else -.30
            elif t >= 15:
                label, front = 'Keypad', -.295 if c[0]>110 else -.275
            elif r<=8:
                label, front = 'Receipt housing', -.105
            elif 10<=l and r<=22 and 6<=t and b<=13:
                label, front = 'Display glass', -.045
            else:
                label, front = 'Monitor casing', -.095
        elif direction == 1:
            label, front = 'Rear access panel', -.25
            rear = .394 if opened and b>=20 else .30 if b>=16 else .095
        else:
            label, front = 'Side casting', -.25 if c[0]<100 else -.253
        yield part(f'{label} {l}.{t}', [(l-16)/32,front,height(b)], [(r-16)/32,rear,height(t)],
                   '#%02X%02X%02X' % c[:3])


def author(check):
    src = Sources()
    entries = []
    for i,name in enumerate(IDS):
        closed,opened = [src.frame(ART, state, i) for state in (BASE, BASE+'-open')]
        assert Image.alpha_composite(closed, opened).getchannel('A').tobytes()==opened.getchannel('A').tobytes()
        poses = {state:dict(frames=[dict(parts=list(geometry(image,i,image is opened)))],delays=[1])
                 for state,image in [(BASE,closed),(BASE+'-open',opened)]}
        entries.append(dict(type='cmu3DModel', id=name, status='draft', label='Novaris register',
            sourcePrototypes=[OWNER] if i==0 else [],referencePrototype=OWNER, referenceRsi=ART,
            referenceState=BASE, sourceDirections=4, referenceDirection=i, directionalModels=IDS,
            sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
            yawOffset=RSI_YAW_OFFSET[i], placement='surface', spriteStates=poses,
            parts=deepcopy(poses[BASE]['frames'][0]['parts']),
            description='Stock drawer poses and stepped display. See SOURCES_MAP_TILLS.md.'))
    export_batch(MODEL,'author_map_tills.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
