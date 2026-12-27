"""Check differently painted aircraft panels where they overlap in saved ship coordinates."""
from collections import Counter,defaultdict
from graphlib import TopologicalSorter
import math
import re
import json

import numpy as np
from PIL import Image

import build_models as bm
from inventory import component_map,load_yaml
from scene import radians


def order_panels(models,resolver):
    roots={p:m for m in models for p in m['sourcePrototypes']}
    by_id={m['id']:m for m in models}
    source={p:component_map(resolver.resolve(p)) for p in roots}
    graph=defaultdict(set)
    top={m['id']:max(bm.vector(p['max'])[2] for p in m['parts']) for m in models}
    depths={'Walls':-2,'HighFloorObjects':-5,'FloorObjects':-13,'Overdoors':10,'WallTops':-1}
    stats=Counter()
    cache={}
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placements=defaultdict(list)
        for group in re.split(rb'(?m)^- proto: ',path.read_bytes())[1:]:
            raw,_,body=group.partition(b'\n')
            ref=raw.decode().strip()
            if ref not in roots:
                continue
            spr=source[ref]['Sprite']
            for record in load_yaml(body)['entities']:
                saved={c['type']:c for c in record.get('components',[])}
                assert 'Sprite' not in saved
                xf={**source[ref].get('Transform',{}),**saved.get('Transform',{})}
                x,y=map(float,xf['pos'].split(','))
                yaw=radians(xf.get('rot',0))
                turn=round(yaw/(math.pi/2))%4
                assert abs(math.sin(yaw*2))<1e-4
                model=roots[ref]
                d=0
                if 'directionalModels' in model:
                    d=(0,2,1,3)[turn]
                    model=by_id[model['directionalModels'][d]]
                key=model['id'],turn
                if key not in cache:
                    folder=bm.resource_file(model['referenceRsi'])
                    img=Image.open(folder/(model['referenceState']+'.png')).convert('RGBA')
                    if model['sourceDirections']==4:
                        size=json.loads((folder/'meta.json').read_bytes())['size']
                        w,h=size['x'],size['y']
                        ix,iy=d%(img.width//w)*w,d//(img.width//w)*h
                        img=img.crop((ix,iy,ix+w,iy+h))
                    elif turn:
                        img=img.rotate(90*turn,expand=True)
                    cache[key]=np.asarray(img)
                im=cache[key]
                dx,dy=map(float,model['groundOffset'].split(','))
                if model.get('rotateGroundOffset'):
                    c,s=math.cos(yaw),math.sin(yaw)
                    dx,dy=dx*c-dy*s,dx*s+dy*c
                x,y=x+dx,y+dy
                px,py=round(x*32-im.shape[1]/2),round(-y*32-im.shape[0]/2)
                sort=(depths[spr['drawdepth']],spr.get('renderOrder',0),-y,record['uid'])
                placements[xf['parent']].append((sort,px,py,model['id'],im))
                stats['placements']+=1
        for group in placements.values():
            ordered=sorted(group,key=lambda r:r[0])
            for n,(_,ax,ay,lower,a) in enumerate(ordered):
                for _,bx,by,upper,b in ordered[n+1:]:
                    x,y=max(ax,bx),max(ay,by)
                    w,h=min(ax+a.shape[1],bx+b.shape[1])-x,min(ay+a.shape[0],by+b.shape[0])-y
                    if w<=0 or h<=0:
                        continue
                    aa=a[y-ay:y-ay+h,x-ax:x-ax+w]
                    bb=b[y-by:y-by+h,x-bx:x-bx+w]
                    if np.any((aa[:,:,3]>=128)&(bb[:,:,3]>=128)&np.any(aa!=bb,axis=2)):
                        stats['overlapping pairs']+=1
                        graph[upper].add(lower)
    assert stats['placements']>=len(roots)
    for uid in TopologicalSorter(graph).static_order():
        required=max([top[uid],*[top[lower]+.001 for lower in graph[uid]]])
        delta=required-top[uid]
        if delta<=0:
            continue
        stats['raised poses']+=1
        for part in by_id[uid]['parts']:
            for key in ('min','max'):
                x,y,z=bm.vector(part[key])
                part[key]=f'{x:.6f}, {y:.6f}, {z+delta:.6f}'
        top[uid]=required
    assert all(top[upper]>top[lower] for upper,lowers in graph.items() for lower in lowers)
    return stats
