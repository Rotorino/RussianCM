"""Fit the fixed gallery masks, knives and skulls to the actual overlapping shield assemblies."""
from collections import defaultdict
from graphlib import TopologicalSorter
import json
from math import floor

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_gallery_shields import SHIELDS,WALL_FACE,relief
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from measure_architecture_hunter_gallery import CENTER


# Both trophies flank the same north–south partition on the lower Hunter deck.
SIDE_MOUNTS = {
    'CMUHunterShipPlacedObjItemSkullRavagerRavagerSkullSouthOffset24xNeg4': -1,
    'CMUHunterShipPlacedObjItemSkullWarriorWarriorSkullSouthOffsetNeg26x0': 1,
}


def prepare():
    art=Sources()
    rows=json.loads((GENERATED/'architecture-hunter-gallery-inventory.json').read_bytes())['mounts']
    evidence={(r['path'],r['uid']):r for r in json.loads((GENERATED/'architecture-hunter-gallery-backing.json').read_bytes())}
    for r in rows:
        support=evidence[r['path'],r['uid']]
        r['wallRow']=support['wallRow']
        r['backing']=.7 if '0.7' in support['hull'] else WALL_FACE
    by_ref={r['prototype']:r for r in rows}
    assert all((r['backing'],r['wallRow'])==(by_ref[r['prototype']]['backing'],by_ref[r['prototype']]['wallRow']) for r in rows)
    pixels={k:np.asarray(art.frame(r['source'],r['state'])) for k,r in by_ref.items()}
    stacks=defaultdict(list)
    priority={'SmallObjects':0,'WallMountedItems':1,'Overdoors':2}
    for i,row in enumerate(rows):
        x,y=row['origin']; dx,dy=row['offset']
        key=(priority[row['drawDepth']],-y-dy,row['uid'])
        for py,px in zip(*np.where(pixels[row['prototype']][:,:,3]>0)):
            stacks[row['path'],row['grid'],y+row['wallRow'],round((x+dx)*32)+int(px),round((dy-row['wallRow'])*32)-int(py)].append((key,i,int(py),int(px)))
    graph={k:set() for k in by_ref}
    links=defaultdict(list)
    for stack in stacks.values():
        stack.sort()
        for lower,upper in zip(stack,stack[1:]):
            _,i,py,px=lower; _,j,qy,qx=upper
            low,high=rows[i]['prototype'],rows[j]['prototype']
            graph[high].add(low);links[high].append((low,py,px,qy,qx))
    front={}; back={}
    y,x=np.indices((32,32))
    for k in TopologicalSorter(graph).static_order():
        row=by_ref[k]; state=row['state']; mask=pixels[k][:,:,3]>0
        back[k]=np.full((32,32),round((row['backing']-WALL_FACE)*32,6))
        for low,py,px,qy,qx in links[k]:
            back[k][qy,qx]=max(back[k][qy,qx],front[low][py,px])
        if state in SHIELDS:
            assert not back[k].any()
            front[k]=relief(state)
        else:
            # The face remains one joined solid across the highest backing relief.
            base=back[k].max()
            if state=='predknife':
                depth=np.where((y>=23)&(y<=28),2,1)
            elif state=='pred_mask1_ebony':
                depth=np.where((y>=13)&(y<=17)&(x>=13)&(x<=18),4,2)
            elif state.startswith('hunter_armor_prop'):
                depth=np.where((y>=9)&(y<=21)&(abs(x-16)<=5),4,2)
            elif state=='spine':
                depth=np.where((x>=15)&(x<=17),3,2)
            else:
                ys=np.where(mask)[0]
                depth=np.where((y>=ys.min()+2)&(y<=ys.min()+int((ys.max()-ys.min())*.60)),5,3)
            front[k]=base+depth
    return art,rows,by_ref,pixels,stacks,back,front


def parts_for(batch,image,back,front,center,side=0):
    parts=[]
    mask=image[:,:,3]>0
    for lo,hi in sorted(set(zip(back[mask].tolist(),front[mask].tolist()))):
        layer=image.copy()
        layer[(back!=lo)|(front!=hi)]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(layer)):
            low=np.array(((l-16)/32,-WALL_FACE-hi/32,center+(16-b)/32))
            high=np.array(((r-16)/32,-WALL_FACE-lo/32,center+(16-t)/32))
            rotation={}
            if side:
                x,y=(low[:2]+high[:2])/2
                shift=np.array((-side*y-x,side*x-y,0))
                low+=shift
                high+=shift
                rotation['yaw']=side*90
            parts.append(box('painted relief',low,high,'#FFFFFF',surface=batch.surface(crop),
                             surfaceAxis='XZ',**rotation))
    return parts


def main():
    art,rows,by_ref,pixels,stacks,back,front=prepare()
    batch=SurfaceBatch('hunter_gallery_trophies','HunterGalleryTrophies','CMU3DHunterGalleryTrophyArt')
    # The knife awaits its sarcophagus fit. The throne-side skull has its own model file.
    held={'CMUHunterShipPlacedObjItemWeaponYautjaKnifePredknifeSouthOffset0x11',
          'CMUHunterShipObjItemSkullDroneDroneSkullSouth'}
    models=[]
    for ref,row in sorted(by_ref.items()):
        state=row['state']
        if state in SHIELDS or ref in held:
            continue
        src=row['source']; dx,dy=row['offset']; wall_row=row['wallRow']
        side=SIDE_MOUNTS.get(ref,0)
        if side:
            assert all(any(h['dx']==-side and h['dy']==0 for h in r['hosts'])
                       for r in rows if r['prototype']==ref)
        ground_x=-side if side else dx
        parts=parts_for(batch,pixels[ref],back[ref],front[ref],CENTER+dy-wall_row,side)
        meta=next(s for s in art.metadata[src]['states'] if s['name']==state)
        assert not meta.get('delays')
        models.append(dict(type='cmu3DModel',id='CMU3DGallery'+ref,label='Hunter gallery '+state.replace('_',' '),
                           status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,
                           referenceDirection=0,sourceDirections=meta.get('directions',1),sourcePinnedFacing=True,
                           sourceSpriteOffset=f'{dx:g},{dy:g}',groundOffset=f'{ground_x:g},{wall_row:g}',parts=parts,
                           spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                           description='Fixed gallery decoration registered to its stock wall elevation. Rear profile fits the saved underlying relief. Mounting height, fore-aft projection and profile depths are inferred.'))
        batch.credit(src,art.metadata[src])
    batch.write(models)
    print(len(models),'mounted gallery trophy definitions; max parts',max(len(m['parts']) for m in models))


if __name__=='__main__':
    main()
