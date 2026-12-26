"""Check stock lamp composition, doors, and clearance in the saved locker banks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from placement import vector
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,art,rsi,state):
    image=art.frame(rsi,'base')
    safe=rsi.endswith('/safe.rsi')
    bottom=image.getbbox()[3]
    dx=.11 if safe else 0
    width=40 if safe else 32
    scale=20 if safe else 17
    if state!='open':
        image=Image.alpha_composite(image,art.frame(rsi,'closed'))
        image=Image.alpha_composite(image,art.frame(rsi,state))
    stock=np.array(image)
    y,x=np.where(stock[:,:,3]>0)
    if state=='open':
        leaf=art.frame(rsi,'open')
        l,_,r,_=leaf.getbbox()
        keep=(x<l)|(x>=r)
        x,y=x[keep],y[keep]
    _,paint=trace(node,np.c_[dx+(x-15.5)/width,(bottom-.5-y)/scale],front=True,highest=True)
    assert np.array_equal(paint,stock[y,x]),(rsi,state,np.sum(np.any(paint!=stock[y,x],axis=1)))
    if state=='open':
        for col in range(l,r):
            strip=leaf.crop((col,0,col+1,32))
            _,top,_,end=strip.getbbox()
            coords=np.c_[np.full(end-top,dx+(col-15.5)/width),(((31-top if col>=6 else 18) if safe else bottom-6)-.5-np.arange(end-top))/scale]
            _,paint=trace(node,coords,front=True,highest=True)
            ink=np.array(strip)[top:end,0]
            mask=ink[:,3]>0
            assert np.array_equal(paint[mask],ink[mask]),(rsi,col)
    return len(x)


def envelope(parts):
    result=[]
    for p in parts:
        lo,hi=map(lambda key:np.array(vector(p[key])),('min','max'))
        a=np.radians(p.get('yaw',0))
        c,s=abs(np.cos(a)),abs(np.sin(a))
        half=np.array([[c,s,0],[s,c,0],[0,0,1]])@((hi-lo)/2)
        mid=(hi+lo)/2
        mid[1]*=-1
        result.append([(mid-half)[[0,2,1]],(mid+half)[[0,2,1]]])
    return np.array(result)


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_ship_lockers.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for name,m in models.items():
        for state in m['spriteStates']:
            nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,scene_name=state)
            frames.append(dict(model=name,state=state,pixels=check(nodes[None],trace,art,m['referenceRsi'],state)))
    rows=json.loads((GENERATED/'architecture-ship-lockers.json').read_bytes())['placements']
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in rows:
                if r['path']!=path:
                    continue
                u=r['uid']
                n=nodes[u]
                m=models[n['extras']['modelId']]
                x,y,_=r['world']
                assert np.allclose(n['translation'],[x,0,-y],rtol=0,atol=1e-6)
                assert abs(n.get('rotation',[0,0,0,1])[1])<1e-6
                state='locked' if r['components'].get('Lock',{}).get('locked',True) else 'unlocked'
                check(n,trace,art,r['sprite'],state)
                gaps={}
                for pose,definition in m['spriteStates'].items():
                    body=solids[u] if pose==state else envelope(definition['frames'][0]['parts'])+n['translation']
                    assert abs(body[:,0,1].min())<1e-6
                    gaps[pose]={}
                    for k,b in solids.items():
                        if k==u:
                            continue
                        span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                        gap=-span.min(axis=2).max()
                        if gap < -1e-6:
                            print(f.name,u,pose,k,nodes[k]['extras']['modelId'],gap)
                        gaps[pose][k]=round(float(gap),6)
                checks.append(dict(path=path,uid=u,model=m['id'],mode=mode,gaps=gaps,state=state,
                                   missing=[v for v in r['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==96 and len(frames)==24
    differences=[]
    for a,b in zip([r for r in checks if r['mode']=='region'],[r for r in checks if r['mode']=='whole'],strict=True):
        assert a|{'mode':'whole','gaps':b['gaps']}==b
        for state,sites in a['gaps'].items():
            assert sites.keys()==b['gaps'][state].keys()
            for k,dist in sites.items():
                other=b['gaps'][state][k]
                if dist!=other:
                    assert min(dist,other)>.1 and abs(dist-other)<.007,(a['uid'],k,state,dist,other)
                    differences.append(dict(uid=a['uid'],neighbor=k,state=state,region=dist,whole=other))
    assert all(d>=-1e-6 for r in checks for gaps in r['gaps'].values() for d in gaps.values())
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-ship-lockers-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes,clearanceDifferences=differences),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
