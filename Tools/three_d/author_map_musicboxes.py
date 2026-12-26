"""Station jukebox, four abutting cabinet sections following the same stock RSI clock."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

ART='Structures/Machines/jukebox.rsi'
OWNER='Jukebox'
PREFIX='CMU3DMapMusicBox'
BANDS=('Crown','Selector','Grille','Base')
MODEL=bm.WORLD_SOURCE/'cmu_map_musicboxes.yml'


def geometry(image,k):
    top=k*8
    label=BANDS[k]
    for l,r,front,rear in (
        (5,9,-.238,.188),(9,11,-.297,.234),
        (11,22,(-.224,-.271,-.284,-.269)[k],.267),
        (22,24,-.297,.234),(24,28,-.238,.188)):
        for x,y,a,b,c in runs(image.crop((l,top,r,top+8)),l,top):
            assert c[3]==255
            yield part(f'{label} {x}.{y}',[(x-16)/32,front,(32-b)/32],
                       [(a-16)/32,rear,(32-y)/32],'#%02X%02X%02X'%c[:3])


def models():
    src=Sources()
    src.frame(ART,'off')
    timing={s['name']:s.get('delays',[[1]])[0] for s in src.metadata[ART]['states']}
    for i,band in enumerate(BANDS):
        poses={}
        for state in ('off','on','select'):
            frames=[dict(parts=list(geometry(src.frame(ART,state,0,j),i))) for j in range(len(timing[state]))]
            poses[state]=dict(frames=frames,delays=list(timing[state]))
        yield dict(type='cmu3DModel',id=PREFIX+band,label='Jukebox '+band,status='draft',
                   sourcePrototypes=[OWNER] if i==1 else [],referencePrototype=OWNER,
                   referenceRsi=ART,referenceState='off',sourceDirections=1,placement='floor',
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   parts=deepcopy(poses['off']['frames'][0]['parts']),spriteStates=poses,
                   description='See SOURCES_MAP_MUSICBOXES.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_musicboxes.py',list(models()),parser.parse_args().check)
