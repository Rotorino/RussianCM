"""Fit the complete isolated south-facing screen families to their measured hull faces."""
import json
from collections import defaultdict

import numpy as np
from PIL import Image

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def isolated_families():
    all_rows=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    measurements=json.loads((GENERATED/'architecture-hunter-south-screen-faces.json').read_bytes())['placements']
    pairs=json.loads((GENERATED/'architecture-hunter-console-overlap.json').read_bytes())['overlappingPairs']
    shadows={(pair['path'],uid) for pair in pairs for uid in pair['uids']}
    faces={(r['path'],r['uid']):r for r in measurements if r['mode']=='region'}
    families=defaultdict(list)
    for row in all_rows:
        families[row['prototype']].append(row)
    selected={}
    for ref,rows in families.items():
        hits=[faces.get((r['path'],r['uid'])) for r in rows]
        if all(h and h['backed']==h['opaque'] and not h['missingHulls'] and
               (h['path'],h['uid']) not in shadows and set(h['hullDepthFromPivot'])=={'0.522'} for h in hits):
            selected[ref]=list(zip(rows,hits))
    return selected


def main():
    art=Sources()
    batch=SurfaceBatch('hunter_wall_screens','HunterWallScreens','CMU3DHunterWallScreenArt')
    models=[]
    for ref,placements in isolated_families().items():
        row,hit=placements[0]
        state=hit['state']
        assert all(r['spriteOffset']==[0,.75] and h['centerElevation']==hit['centerElevation'] for r,h in placements)
        image=np.array(art.frame(SOURCE,state))
        yy,xx=np.indices(image.shape[:2])
        glass=(xx>=8)&(xx<24)&(yy>=3)&(yy<12)
        keys=(yy>=14)&(yy<23) if state=='terminal' else np.zeros_like(glass)
        parts=[]
        for label,mask,depth in [('screen bezel',~(glass|keys),3/32),('inset display',glass,2.5/32),('key panel',keys,4/32)]:
            region=image.copy()
            region[~mask]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
                parts.append(box(label,((l-16)/32,.522-depth,hit['centerElevation']+(16-b)/32),
                                 ((r-16)/32,.522,hit['centerElevation']+(16-t)/32),'#FFFFFF',
                                 surface=batch.surface(crop),surfaceAxis='XZ'))
        model_id={'terminal':'CMU3DHunterHullSupplyTerminal','smallmonitor':'CMU3DHunterHullSmallMonitor'}[state]
        models.append(dict(type='cmu3DModel',id=model_id,label='Hunter hull '+('supply terminal' if state=='terminal' else 'monitor'),
                           status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=SOURCE,
                           referenceState=state,referenceDirection=0,sourceDirections=4,sourcePinnedFacing=True,
                           sourceSpriteOffset='0,0.75',groundOffset='0,0',parts=parts,
                           spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                           description='Back surface follows the saved hull panel. Mounting elevation, bezel depth, inset glass and keypad projection are inferred.'))
    assert len(models)==2
    batch.credit(SOURCE,art.metadata[SOURCE])
    batch.write(models)


if __name__=='__main__':
    main()
