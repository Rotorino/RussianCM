# CMU14 - saved fixture artwork and contact validation.
"""Dropped medical applicators with and without an empty vial."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_injectors.yml'
from PIL import Image

ART='_RMC14/Objects/Medical/hypospray.rsi'
OWNERS=('CMHypospray','CMHyposprayWithVial')


def frame(src,state):
    # EmptySpriteName is visible over both occupied and unoccupied base states.
    return Image.alpha_composite(src.frame(ART,state),src.frame(ART,'hypospray'))


def geometry(src,state):
    image=frame(src,state)
    for top,end in [(6,10),(10,14),(14,21),(21,24),(24,27)]:
        for l,t,r,b,c in runs(image.crop((0,top,32,end)),top=top):
            if top==6:
                label,height=('Nozzle',.055) if l>=18 else ('Head',.105)
            elif top==10:
                label,height='Neck',.068
            elif top>=21 and r<=12:
                label,height='Detached vial',.075
            elif top==24:
                label,height='Base',.105
            else:
                label,height='Grip',.097
            yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0],
                       [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X' % c[:3])


def author(check):
    src=Sources()
    poses={state:dict(frames=[dict(parts=list(geometry(src,state)))],delays=[1])
           for state in ('empty','hypospray')}
    entries=[]
    for owner,state in zip(OWNERS,poses):
        entries.append(dict(type='cmu3DModel',id='CMU3DMapSmallGoods'+owner,label=owner,status='draft',
            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=ART,referenceState=state,
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            placement='surface',parts=deepcopy(poses[state]['frames'][0]['parts']),spriteStates=deepcopy(poses),
            description='See SOURCES_MAP_INJECTORS.md for initialized layer composition.'))
    export_batch(MODEL,'author_map_injectors.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
