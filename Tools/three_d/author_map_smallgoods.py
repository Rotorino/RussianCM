# CMU14 - saved fixture artwork and contact validation.
"""Loose cable ties and unlit paper rolls."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_smallgoods.yml'
TIES='Objects/Misc/zipties.rsi'
PAPER='Objects/Consumable/Smokeables/Cigarettes/cigarette.rsi'
PROFILES={
    'ZipTie':(TIES,'cuff',('RMCZipties',)),
    'SplitTie':(TIES,'cuff-broken',('ZiptiesBroken',)),
    'UnlitRoll':(PAPER,'unlit-icon',('Cigarette','SoakedCigarette')),
}


def geometry(src,art,state):
    image=src.frame(art,state)
    if art==PAPER:
        # Narrow the underside at the edges of the paper cylinder.
        yield part('Wrapper underside',[-5/32,-5.8/32,0],[4/32,-4.2/32,.012],'#A99D90')
    for l,t,r,b,c in runs(image):
        if art==PAPER:
            label,base,height='Wrapper',.012,.052
        else:
            thick=min(b-t,r-l)>1
            label,base,height=('Lock',0,.04) if thick else ('Band',0,.018)
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,base],
                   [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X' % c[:3])


def author(check):
    src=Sources()
    entries=[]
    for name,(art,state,owners) in PROFILES.items():
        pieces=list(geometry(src,art,state))
        entries.append(dict(type='cmu3DModel',id='CMU3DMapSmallGoods'+name,label=name,status='draft',
            sourcePrototypes=list(owners),referencePrototype=owners[0],referenceRsi=art,referenceState=state,
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            placement='surface',parts=pieces,spriteStates={state:dict(frames=[dict(parts=deepcopy(pieces))],delays=[1])},
            description='See SOURCES_MAP_SMALLGOODS.md for source states.'))
    export_batch(MODEL,'author_map_smallgoods.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
