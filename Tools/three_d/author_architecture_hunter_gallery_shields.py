"""Build fixed Hunter gallery shields from the saved registration and original painted profiles."""
from collections import defaultdict
from math import floor
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from measure_architecture_hunter_gallery import CENTER

SHIELDS = {'shield','ancient_shield','ancient_shield_alt'}
WALL_FACE = .478


def relief(state):
    y,x=np.indices((32,32))
    # The ancient variants have a central boss and a longitudinal rib. The broad
    # standard shield has a raised twin crest above a narrow lower spine.
    result=np.full((32,32),2,dtype=int)
    if state.startswith('ancient'):
        result[(abs(x-15)<=1)&(y>=8)&(y<=24)]=3
        result[(abs(x-15)+abs(y-15))<=3]=4
    else:
        result[(x>=8)&(x<=22)&(y>=5)&(y<=13)]=3
        result[(abs(x-15)<=1)&(y>=13)&(y<=22)]=3
    return result


def main():
    batch=SurfaceBatch('hunter_gallery_shields','HunterGalleryShields','CMU3DHunterGalleryShieldArt')
    art=Sources()
    owners=defaultdict(list)
    for row in json.loads((GENERATED/'architecture-hunter-gallery-inventory.json').read_bytes())['mounts']:
        if row['state'] in SHIELDS:
            owners[row['prototype']].append(row)
    models=[]
    for ref,rows in sorted(owners.items()):
        row=rows[0]
        dx,dy=row['offset']
        wall_row=floor(dy+.5)
        assert all(any(s['dy']==wall_row for s in r['hosts']) and not r['spriteOverride'] for r in rows)
        state=row['state']; src=row['source']
        image=art.frame(src,state); pixels=np.array(image)
        depths=relief(state)
        parts=[]
        for level,name in [(2,'shield body'),(3,'raised crest'),(4,'central boss')]:
            layer=pixels.copy()
            layer[depths!=level]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(layer)):
                parts.append(box(name,((l-16)/32,-WALL_FACE-level/32,CENTER+dy-wall_row+(16-b)/32),
                                 ((r-16)/32,-WALL_FACE,CENTER+dy-wall_row+(16-t)/32),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
        meta=next(s for s in art.metadata[src]['states'] if s['name']==state)
        assert not meta.get('delays')
        model=dict(type='cmu3DModel', id='CMU3DGallery'+ref,label='Hunter gallery '+state.replace('_',' '),
                   status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,
                   referenceDirection=0,sourceDirections=meta.get('directions',1),sourcePinnedFacing=True,
                   sourceSpriteOffset=f'{dx:g},{dy:g}',groundOffset=f'{dx:g},{wall_row:g}',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='South-facing shield fixed to the actual recessed Hunter hull panel. Source offset sets its lateral position and relative elevation. Absolute mounting height, body thickness and raised painted relief are inferred.')
        models.append(model)
        batch.credit(src,art.metadata[src])
    batch.write(models)
    print(len(models),'shield prototypes;',sum(map(len,owners.values())),'saved mounts')


if __name__=='__main__':
    main()
