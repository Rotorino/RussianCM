# CMU14 - saved fixture artwork and contact validation.
"""Area power controller case and independent stock visualizer layers."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_pushbuttons import mounting_frame
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from stock_apc_states import ART, OWNERS, IDS, STATES

MODEL=bm.WORLD_SOURCE/'cmu_map_stockapcs.yml'
WHITE='CMU3DMapBottledfill4X15Y17'


def geometry(source,direction,state,frame):
    image=mounting_frame(source.frame(ART,state,direction,frame),direction)
    center=1.60+(0,6,4,4)[direction]/32
    if not image.getbbox():
        return  # Off frame in a blinking indicator.
    l,t,r,b=image.getbbox()
    for x,y,u,v,c in runs(image):
        extra={}
        if state=='base':
            label='Steel case'
            front,rear=-.593,-.478
            if v==t+1 or u==l+1 or x==r-1:
                label,front='Case flange',-.571
            elif y>=b-3:
                label='Access seam'
        elif state=='panel':
            label,front,rear='Service panel',-.612,-.593
        else:
            label='Channel lamp' if state.startswith('channel-') else 'Charge display'
            front,rear=-.601,-.593
            extra=dict(surface=WHITE,surfaceAxis='XZ',unshaded=True)
        assert c[3]==255
        yield part(f'{label} {x}.{y}',[(x-16)/32,front,center+(16-v)/32],
                   [(u-16)/32,rear,center+(16-y)/32],'#%02X%02X%02X'%c[:3],**extra)


def author(check):
    source=Sources()
    entries=[]
    for i,uid in enumerate(IDS):
        base=list(geometry(source,i,'base',0))
        poses={}
        for state in STATES:
            info=next(s for s in source.metadata[ART]['states'] if s['name']==state)
            delays=info.get('delays',[[1]]*4)[i]
            frames=[]
            for j in range(len(delays)):
                parts=deepcopy(base)
                if state!='base':
                    parts.extend(geometry(source,i,state,j))
                frames.append(dict(parts=parts))
            poses[state]=dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=uid,label='Area power controller '+uid.split('StockApc')[-1],
            status='draft',sourcePrototypes=list(OWNERS) if i==0 else [],referencePrototype=OWNERS[0],referenceRsi=ART,
            referenceState='base',sourceDirections=4,referenceDirection=i,directionalModels=list(IDS),
            sourceSpriteOffset='0,-0.25',sourceSpriteRotates=True,useEntityRotation=True,
            wallMounted=True,parts=base,spriteStates=poses,
            description='See SOURCES_MAP_STOCKAPCS.md for directional case, screen and channel layers.'))
    export_batch(MODEL,'author_map_stockapcs.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
