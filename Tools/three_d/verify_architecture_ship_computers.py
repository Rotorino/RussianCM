"""Replay Bush rows, including the two desk seams and the existing roster machines."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
import build_models as bm
from author_console_variants import frame
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def area(body,other,bearing):
    # The frame overlaps the top inset, count each projected contact only once.
    i,j=np.where(bearing)
    lo=np.maximum(body[i,0],other[j,0])[:,[0,2]]
    hi=np.minimum(body[i,1],other[j,1])[:,[0,2]]
    x,z=(np.unique(np.r_[lo[:,k],hi[:,k]]) for k in (0,1))
    occupied=np.zeros((len(x)-1,len(z)-1),dtype=bool)
    for (a,b),(c,d) in zip(lo,hi):
        occupied[x.searchsorted(a):x.searchsorted(c),z.searchsorted(b):z.searchsorted(d)]=True
    return round(float(np.outer(np.diff(x),np.diff(z))[occupied].sum()),6)


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_ship_computers.yml')
            for m in group if m['type']=='cmu3DModel'}
    refs={ref for m in models.values() for ref in m['sourcePrototypes']}
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        _,delays=frame(state,m.get('referenceDirection',0),0)
        assert m['spriteStates'][state]['delays']==delays
        for i,dt in enumerate(delays):
            opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
            nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,**opts)
            stock=np.array(frame(state,0,i)[0])
            if state=='map':
                y,x=np.where(stock[:,:,3]>0)
                rays=np.c_[(x-15.5)/32,(31.5-y)/32]
            else:
                y,x=np.mgrid[6:13,10:22].reshape(2,-1)
                compact=state!='security_cam'
                rays=np.c_[(x-15.5)/32,(22.5-y)/32]*(.46 if compact else 1)
                if compact:
                    rays[:,1]+=.01
            depth,paint=trace(nodes[None],rays,front=True,highest=True)
            assert np.array_equal(paint,stock[y,x]),(model,i,np.count_nonzero(np.any(paint!=stock[y,x],axis=1)))
            frames.append(dict(model=model,frame=i,displayPixels=len(x)))
    rows=json.loads((GENERATED/'architecture-ship-computers.json').read_bytes())['placements']
    rows=[r for r in rows if r['prototype'] in refs]
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in (r for r in rows if r['path']==path):
                u=r['uid']
                root=nodes[u]
                x,y,yaw=r['world']
                assert np.allclose(root['translation'],[x,.862,-y],atol=1e-6,rtol=0)
                assert abs(np.sin((root['extras']['sourceYaw']-yaw)/2))<1e-6
                model=root['extras']['modelId']
                assert model in models
                body=solids[u]
                contacts={}
                gaps={}
                for k,other in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],other[None,:,1])-np.maximum(body[:,None,0],other[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(u,k,nodes[k]['extras']['modelId'])
                    gap=-span.min(axis=2).max()
                    if gap<.1:
                        gaps[k]=round(float(gap),7)
                    if nodes[k]['extras']['modelId']=='CMU3DRequisitionDesk':
                        bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-other[None,:,1,1]-.002)<1e-6)
                        if bearing.any():
                            contacts[k]=area(body,other,bearing)
                assert contacts,(u,model)
                checks.append(dict(path=path,uid=u,mode=mode,model=model,deskContacts=contacts,clearances=gaps,
                                   missing=[n for n in r['neighbors'] if n['uid'] not in solids]))
    assert len(checks)==24
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-bush-computers-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
