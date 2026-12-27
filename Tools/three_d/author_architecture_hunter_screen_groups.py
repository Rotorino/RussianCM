"""Build wall brackets and interlocking housings for the grouped Hunter screens."""
import json
from copy import deepcopy

import numpy as np
from PIL import Image

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_wall_screens import isolated_families
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from measure_architecture_hunter_gallery import CENTER


def edge_depths(survey):
    orders=json.loads((GENERATED/'architecture-hunter-screen-seam-order.json').read_bytes())['placements']
    fronts={(r['map'],frozenset(r['uids'])):r['frontUid'] for r in orders}
    refs={(r['path'],r['uid']):r['prototype'] for r in survey['placements'] if r['mode']=='region'}
    depths={}
    for seam in survey['seams']:
        path=seam['path']
        left,right=seam['uids']
        winner=fronts[path.rsplit('/',1)[-1].removesuffix('.yml'),frozenset([left,right])]
        for uid,edge in ((left,'right'),(right,'left')):
            layer=(2,3) if uid==winner else (1,2)
            assert depths.setdefault((refs[path,uid],edge),layer)==layer
    return depths


def main():
    survey = json.loads((GENERATED/'architecture-hunter-screen-mounts.json').read_bytes())
    inventory = json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())
    rows = {r['prototype']: r for r in inventory['placements']}
    art = Sources()
    batch = SurfaceBatch('hunter_screen_groups','HunterScreenGroups','CMU3DHunterScreenGroupArt')
    models = []
    isolated = isolated_families()
    depths = edge_depths(survey)
    for ref, measured in survey['commonByPrototype'].items():
        if ref in isolated:
            continue
        row = rows[ref]
        state = row['visibleLayers'][0]['state']
        frame = np.array(art.frame(SOURCE,state))
        dx,dy = row['spriteOffset']
        z = CENTER + (round(32*dy)-23)/32
        l,t,r,b = measured['pixelEdges']
        parts = [box('rear mounting pad',((l-16)/32,.522-1/32,z+(16-b)/32),
                     ((r-16)/32,.522,z+(16-t)/32),'#141414')]
        yy,xx = np.indices(frame.shape[:2])
        edge = (yy>=1)&(yy<=12)
        left = edge & (xx==6)
        right = edge & (xx==25)
        glass = (xx>=8)&(xx<24)&(yy>=3)&(yy<12)
        keys = (yy>=14)&(yy<23) if state=='terminal' else np.zeros_like(glass)
        for label,mask,back,front in [
            ('left bezel lip',left,*depths.get((ref,'left'),(2,3))),
            ('right bezel lip',right,*depths.get((ref,'right'),(1,2))),
            ('screen bezel',~(left|right|glass|keys),1,3),
            ('inset display',glass,1,2.5),('key panel',keys,1,4)]:
            region = frame.copy()
            region[~mask] = 0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
                parts.append(box(label,((l-16)/32,.522-front/32,z+(16-b)/32),
                                 ((r-16)/32,.522-back/32,z+(16-t)/32),'#FFFFFF',
                                 surface=batch.surface(crop),surfaceAxis='XZ'))
        suffix = ref.split('SouthOffset')[1]
        kind = 'Terminal' if state=='terminal' else 'Monitor'
        models.append(dict(type='cmu3DModel',id='CMU3DHunterGroup'+kind+suffix,
                           label='Hunter hull '+kind.lower(),status='draft',sourcePrototypes=[ref],
                           referencePrototype=ref,referenceRsi=SOURCE,referenceState=state,
                           referenceDirection=0,sourceDirections=4,sourcePinnedFacing=True,
                           sourceSpriteOffset=f'{dx},{dy}',groundOffset=f'{round(32*dx)/32},0',
                           parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                           description='Saved hull contact and source screen registration. Bracket thickness, panel elevation and bezel lip depths are inferred.'))
    assert len(models)==9
    compact=deepcopy(next(m for m in models if m['id']=='CMU3DHunterGroupMonitor7x23'))
    compact.update(id=compact['id']+'Glass',sourcePrototypes=[],
                   description='Low-profile housing at the saved red window. The hull-to-window gap is 0.022 tiles. The right bezel projects beyond the glass to meet the neighboring screen. Housing thickness is inferred.')
    for part in compact['parts']:
        for bound in ('min','max'):
            x,y,z=map(float,part[bound].split(','))
            if part['label']!='right bezel lip' or bound!='min':
                y=.522-(.522-y)*.22
            part[bound]=f'{x:.7f}, {y:.7f}, {z:.7f}'
    compact['spriteStates']['smallmonitor']['frames'][0]['parts']=compact['parts']
    models.append(compact)
    batch.credit(SOURCE,art.metadata[SOURCE])
    batch.write(models)


if __name__=='__main__':
    main()
