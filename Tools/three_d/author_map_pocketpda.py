# CMU14 - saved fixture artwork and contact validation.
"""Dropped passenger PDA with independently switched ID lamp."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_pocketpda.yml'
ART='Objects/Devices/pda.rsi'
PROFILES={'PassengerPDA':(ART,'pda',('PassengerPDA',))}


def geometry(src,art,state):
    for l,t,r,b,c in runs(src.frame(art,state)):
        if b<=8:
            label,height='Antenna',.043
        elif l>=9 and r<=22 and t>=11 and b<=19:
            label,height='Inset screen',.058
        else:
            label,height='Case',.072
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X' % c[:3])
    # Preserve the red base pixel beneath the independently switched green LED.
    for l,t,r,b,c in runs(src.frame(art,'id_overlay')):
        yield part('ID lamp',[(l-16)/32,(16-b)/32,.072],[(r-16)/32,(16-t)/32,.075],
                   '#%02X%02X%02X' % c[:3],surface='CMU3DMapBottledfill4X15Y17',unshaded=True)


def author(check):
    src=Sources()
    entries=[]
    for name,(art,state,owners) in PROFILES.items():
        pieces=list(geometry(src,art,state))
        entries.append(dict(type='cmu3DModel',id='CMU3DMapSmallGoods'+name,label=name,status='draft',
            sourcePrototypes=list(owners),referencePrototype=owners[0],referenceRsi=art,referenceState=state,
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            placement='surface',parts=pieces,spriteStates={state:dict(frames=[dict(parts=deepcopy(pieces))],delays=[1])},
            description='See SOURCES_MAP_POCKETPDA.md for source states.'))
    export_batch(MODEL,'author_map_pocketpda.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
