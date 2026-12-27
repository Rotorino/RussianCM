# CMU14 - saved fixture artwork and contact validation.
"""The worn rectangular scrap plate imported with Bosenmori."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_bosenscrap.yml'
ART = 'CMU14/Bosenmori/Exact/7a1e0023eb742390ac1e.rsi'
OWNER = 'CMUBosenmoriExactf09fa2fa3b1465b2'
ID = 'CMU3DMapBosenScrap'


def geometry(image):
    for l,t,r,b,c in runs(image):
        # The discolored field is a common bearing face. The chipped,
        # chamfered outer edge and darker underside sit below it.
        if t>=23:
            label,height='Lower lip',.017
        elif t<9 or l==8 or r==24:
            label,height='Worn rim',.025
        else:
            label,height='Plate',.032
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X%02X'%c)


def author(check):
    parts=list(geometry(Sources().frame(ART,'source')))
    entry=dict(type='cmu3DModel',id=ID,status='draft',label='Bosenmori scrap',
               sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=ART,
               referenceState='source',referenceDirection=0,sourceDirections=1,sourceSpriteOffset='0,0',
               placement='surface',parts=parts,
               spriteStates={'source':dict(frames=[dict(parts=parts)],delays=[1])},
               description='See SOURCES_MAP_BOSENSCRAP.md for the original import.')
    export_batch(MODEL,'author_map_bosenscrap.py',[entry],check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
