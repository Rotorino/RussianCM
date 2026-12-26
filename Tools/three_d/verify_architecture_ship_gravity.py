"""Trace both layers, four clock intervals and all twelve foot contacts."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from architecture_staged_batch import DRAFTS
from author_architecture_ship_gravity import CASE,CORE,NAME,SILL
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
import sprite_states


def check(node,trace,art,state,index):
    im=art.frame(CASE,state)
    if state=='on':
        im.alpha_composite(art.frame(CORE,'activated',0,index),(32,32))
    stock=np.asarray(im)
    y,x=np.where(stock[:,:,3]>0)
    _,paint=trace(node,np.c_[(x-47.5)/32,SILL+(95.5-y)/34],front=True,highest=True)
    assert np.array_equal(paint,stock[y,x]),(state,index,np.any(paint!=stock[y,x],axis=1).sum())
    return len(x)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-gravity'
    art=Sources()
    model,=[m for _,group in bm.model_files(DRAFTS/'colony_architecture_ship_gravity.yml') for m in group if m['type']=='cmu3DModel']
    root=bm.ROOT/'Resources/Textures'
    images,_=sprite_states.viewer_references(model,lambda name:root/name,lambda image:image.copy())
    assert len(images)==5
    frames={}
    for state in ('on','off'):
        delays=model['spriteStates'][state]['delays']
        for i,dt in enumerate(delays):
            opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
            nodes,trace=placed_meshes(out/(NAME+'.glb'),standalone=True,**opts)
            frames[f'{state}/{i}']=check(nodes[None],trace,art,state,i)
    row,=json.loads((GENERATED/'architecture-ship-gravity.json').read_bytes())['placements']
    records=[]
    for mode in ('region','whole'):
        path=out/f'USSBushMultiZ0-{mode}.glb'
        nodes,trace=placed_meshes(path)
        solids=bounds(path.read_bytes())
        u=row['uid']
        assert u==987 and nodes[u]['translation']==[-5.5,0,62.5]
        check(nodes[u],trace,art,'on',0)
        body=solids[u]
        feet=np.where(body[:,0,1]<.04)[0]
        assert len(feet)==12
        supported=set()
        gaps={}
        for k,b in solids.items():
            if k==u:
                continue
            span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
            gap=float(-span.min(axis=2).max())
            assert gap>=-1e-6,(k,gap)
            gaps[k]=round(gap,6)
            if nodes[k]['extras']['modelId']=='CMU3DMetalCatwalk':
                supported.update(i for i in feet if np.any((span[i,:,0]>1e-5)&(span[i,:,2]>1e-5)&(abs(span[i,:,1])<1e-6)))
        assert set(feet)==supported,(feet,supported)
        assert all(gaps[k]>0 for k in [4014,4015,4018,4022,4387,4388,4389])
        records.append(dict(path=row['path'],uid=u,mode=mode,gaps=gaps,feet=len(feet),
                            missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert records[0]|{'mode':'whole'}==records[1]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-gravity-review.json').write_text(json.dumps(
        dict(placements=records,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
