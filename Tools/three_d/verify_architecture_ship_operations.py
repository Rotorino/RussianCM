"""Read projected LCD and keyboard colors and the actual paired terminal spacing."""
from hashlib import sha256
import json
from pathlib import Path
import os
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_operations import IDS,RSI
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
import build_models as bm


def check(node,trace,image,scale,yaw):
    stock=np.array(image)
    y,x=np.where(stock[:,:,3]>0)
    c,s=round(np.cos(yaw)),round(np.sin(yaw))
    for keys in (True,False):
        mask=(y>=16)==keys
        px,py=x[mask],y[mask]
        u=(px-15.5)*scale
        if keys:
            v=.055+(py-15.5)/32
            _,paint=trace(node,np.c_[c*u+s*v,c*v-s*u],highest=True)
        else:
            sign=s or c
            _,paint=trace(node,np.c_[sign*u,(22.5-py)/32],side=bool(s),front=bool(c),
                          lowest=sign<0,highest=sign>0)
        assert np.array_equal(paint,stock[py,px]),(yaw,keys,np.any(paint!=stock[py,px],axis=1).sum())
    return len(x)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-operations'
    doc=json.loads((GENERATED/'architecture-ship-operations.json').read_bytes())
    rows=doc['placements']
    art=Sources()
    art.frame(RSI,'on')
    times=next(s for s in art.metadata[RSI]['states'] if s['name']=='on')['delays']
    frames={}
    for d,name in enumerate(IDS):
        for i,dt in enumerate(times[d]):
            nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,animation='on',seconds=sum(times[d][:i])+dt/2)
            frames[f'{name}/{i}']=check(nodes[None],trace,art.frame(RSI,'on',0,i),1/48 if d==2 else 1/36 if d==1 else 1/32,0)
    assert len(frames)==48
    checks=[]
    for path,digest in doc['sources'].items():
        assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==digest
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in rows:
                if r['path']!=path:
                    continue
                uid=r['uid']
                node=nodes[uid]
                x,y,yaw=r['world']
                d={0:0,1:2,-1:3,2:1}[round(yaw*2/np.pi)]
                assert node['extras']['modelId']==IDS[d],(uid,node['extras']['modelId'])
                assert np.allclose(np.array(node['translation'])[[0,2]],[x,-y],atol=1e-5,rtol=0)
                check(node,trace,art.frame(RSI,'on',0,0),1/48 if d==2 else 1/36 if d==1 else 1/32,yaw)
                body=solids[uid]
                gaps={}
                for k,b in solids.items():
                    if k==uid:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=float(-span.min(axis=2).max())
                    assert gap>=-1e-6,(uid,k,gap)
                    gaps[k]=round(gap,6)
                if uid in (30282,5996,6395):
                    assert abs(body[:,0,1].min())<1e-6
                else:
                    assert body[:,0,1].min()>.85 and any(abs(gaps.get(n['uid'],1)-.002)<1e-5
                        for n in r['neighbors'] if 'Table' in n['prototype']),(uid,gaps)
                if uid==24860:
                    assert gaps[27086]==.019
                checks.append(dict(path=path,mode=mode,uid=uid,model=IDS[d],pivot=node['translation'],gaps=gaps,
                    missing=[n for n in r['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==22
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-operations-review.json').write_text(json.dumps(
        dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
