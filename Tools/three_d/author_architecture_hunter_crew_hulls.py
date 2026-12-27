"""Build the three fixed south-facing Hunter crew monitors from their saved hull contacts."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    rows = json.loads((GENERATED/'architecture-hunter-crew-monitors.json').read_bytes())['placements']
    survey = json.loads((GENERATED/'architecture-hunter-crew-hull-faces.json').read_bytes())
    faces = {r['uid']: r for r in survey['placements'] if r['mode'] == 'region'}
    art = Sources()
    batch = SurfaceBatch('hunter_crew_hulls','HunterCrewHulls','CMU3DHunterCrewHullArt')
    models = []
    for row in rows:
        if row['uid'] not in faces:
            continue
        face = faces[row['uid']]
        assert face['padDepths']==[.522] and face['padSamples']==40
        # Stored offsets were rounded to four decimal places on import.
        height = face['centerElevation'] + round(row['spriteOffset'][1]*32)/32-row['spriteOffset'][1]
        src = row['stockSprite']['sprite']
        state = face['state']
        art.frame(src,state)
        meta = next(s for s in art.metadata[src]['states'] if s['name']==state)
        delays = meta.get('delays',[[1]])[0]
        frames = []
        for i in range(len(delays)):
            im = np.array(art.frame(src,state,0,i))
            l,t,r,b = face['padEdges']
            parts = [box('rear mounting pad',((l-16)/32,.522-1/32,height+(16-b)/32),
                         ((r-16)/32,.522,height+(16-t)/32),'#282729')]
            y,x = np.indices(im.shape[:2])
            glass = (x>=8)&(x<24)&(y>=3)&(y<12)
            shared = (x==6)&(y>=1)&(y<=21) if row['uid']==103474 else np.zeros_like(glass)
            if shared.any():
                # The adjacent terminal already owns the front of this strip.
                # Return the folded lip into the back of our own next column.
                assert (im[1:22,7,3] == 255).all()
                parts.append(box('folded bezel return',((7-16)/32,.522-1/32,height+(16-22)/32),
                                 ((8-16)/32,.522-.5/32,height+(16-1)/32),'#151515'))
            for label,mask,back,depth in [('bezel',~(glass|shared),1/32,3/32),
                                           ('display',glass,1/32,2.5/32),
                                           ('shared rear lip',shared,.5/32,1/32)]:
                pixels = im.copy()
                pixels[~mask]=0
                for l,t,r,b,crop in opaque_rects(Image.fromarray(pixels)):
                    part = box(label,((l-16)/32,.522-depth,height+(16-b)/32),
                               ((r-16)/32,.522-back,height+(16-t)/32),'#FFFFFF',
                               surface=batch.surface(crop),surfaceAxis='XZ')
                    part['unshaded']=True
                    parts.append(part)
            frames.append(dict(parts=parts))
        model = dict(type='cmu3DModel',id='CMU3DHunterCrewHull'+row['prototype'].split('SouthOffset')[1],
                     label='Hunter hull crew monitor',status='draft',sourcePrototypes=[row['prototype']],
                     referencePrototype=row['prototype'],referenceRsi=src,referenceState=state,
                     referenceDirection=0,sourceDirections=4,sourcePinnedFacing=True,
                     sourceSpriteOffset=row['stockSprite']['offset'],groundOffset=f"{round(row['spriteOffset'][0]*32)/32},0",
                     parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
                     description='A rear pad meets the cabin-facing hull. Mount elevation, pad and bezel depths are inferred.')
        models.append(model)
        shade = deepcopy(model)
        shade.update(id=model['id']+'Shaded',sourcePrototypes=[])
        for f in shade['spriteStates'][state]['frames']:
            for part in f['parts']:
                part.pop('unshaded',None)
        models.append(shade)
        batch.credit(src,art.metadata[src])
    assert len(models)==6
    batch.write(models)


if __name__=='__main__':
    main()
