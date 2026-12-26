"""Animated silicon poster on cut paper with two synchronized halves."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

ART='_RMC14/Structures/Wallmounts/posters.rsi'
OWNER='CMPosterSilicon'
ID='CMU3DMapSiliconPrint'
MODEL=bm.WORLD_SOURCE/'cmu_map_silicons.yml'
HEIGHT=1.9


def geometry(image,left):
    for x,y,r,b,c in runs(image.crop((left,9,left+7,29)),left,9):
        yield part(f'Ink {x}.{y}',[(x-16)/32,-.488,HEIGHT+(16-b)/32],
                   [(r-16)/32,-.486,HEIGHT+(16-y)/32],'#'+bytes(c).hex().upper())


def models():
    source=Sources()
    images=[source.frame(ART,'silicon',0,j) for j in range(2)]
    for image in images:
        assert image.getbbox()==(9,9,23,29) and image.crop(image.getbbox()).getchannel('A').getextrema()==(255,255)
    delays=next(s['delays'][0] for s in source.metadata[ART]['states'] if s['name']=='silicon')
    spec=dict(type='cmu3DModel',status='draft',referencePrototype=OWNER,referenceRsi=ART,referenceState='silicon',
              sourceDirections=1,referenceDirection=0,description='See SOURCES_MAP_SILICONS.md.')
    backing=part('Paper backing',[-7/32,-.486,HEIGHT-13/32],[7/32,-.478,HEIGHT+7/32],'#B8AD95')
    yield dict(spec,id=ID,label='Silicon poster backing',sourcePrototypes=[OWNER],parts=[backing],wallMounted=True)
    for suffix,left in (('Left',9),('Right',16)):
        frames=[dict(parts=list(geometry(image,left))) for image in images]
        yield dict(spec,id=ID+suffix,label='Silicon print '+suffix,sourcePrototypes=[],sourceSpriteOffset='0,0',
                   sourceSpriteRotates=True,useEntityRotation=True,parts=deepcopy(frames[0]['parts']),
                   spriteStates=dict(silicon=dict(frames=frames,delays=list(delays))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_silicons.py',list(models()),parser.parse_args().check)
