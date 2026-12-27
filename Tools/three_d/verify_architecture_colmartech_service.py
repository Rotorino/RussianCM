"""Compare the unsimplified cabinet animations and their real deck contacts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_colmartech_service import FAMILIES,FITTED,PREFIX,RSI
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
import scene


def check(art,rsi,state,index,height,node,trace,width=1):
    image=art.frame(rsi,state,0,index)
    if 'corp_wardrobe' not in rsi:
        image=Image.alpha_composite(art.frame(rsi,'off'),image)
    y,x=np.indices((32,32))
    rays=np.c_[(x.ravel()-15.5)*width/32,(31.5-y.ravel())/19+height]
    _,color=trace(node,rays,front=True,highest=True)
    paint=color.reshape(32,32,4)
    stock=np.asarray(image)
    mask=stock[:,:,3]>0
    assert np.array_equal(paint[:,:,3],stock[:,:,3]),(rsi,state,index,height)
    assert np.array_equal(paint[mask],stock[mask]),(rsi,state,index,height)
    return int(mask.sum())


def main(out):
    art=Sources()
    frames=[]
    sources={}
    for key,(family,cycles) in FAMILIES.items():
        rsi=RSI.replace('clothing.rsi',key+'.rsi')
        sources[rsi]=family
        for suffix,h in [('',0)]+([('RaisedDeck',FITTED[family][1])] if family in FITTED else [])+([('Inset',.17)] if family=='Medical' else []):
            model=PREFIX+family+suffix
            width=.92 if suffix=='Inset' else .96 if suffix and family=='Wardrobe' else 1
            for state in cycles:
                art.frame(rsi,state)
                meta=next(s for s in art.metadata[rsi]['states'] if s['name']==state)
                delays=meta.get('delays',[[1]])[0]
                for i,dt in enumerate(delays):
                    opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
                    nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,**opts)
                    samples=check(art,rsi,state,i,h,nodes[None],trace,width)
                    frames.append(dict(model=model,state=state,frame=i,samples=samples))
    rows=json.loads((GENERATED/'architecture-colmartech-inventory.json').read_bytes())['placements']
    rows=[r for r in rows if r['sprite'] in sources]
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for row in (r for r in rows if r['path']==path):
                u=row['uid']
                root=nodes[u]
                family=sources[row['sprite']]
                host,height=FITTED.get(family,(None,0))
                supports=[n['uid'] for n in row['neighbors'] if n['delta']==[0,0] and n['prototype']==host]
                inset=family=='Medical' and row['components']['Transform'].get('anchored') is False and any(
                    n['prototype']==host and np.allclose(n['delta'],[.15,-.25]) for n in row['neighbors'])
                if inset:
                    supports=[n['uid'] for n in row['neighbors'] if n['prototype']==host and np.allclose(n['delta'],[.15,-.25])]
                width=.92 if inset else .96 if supports and family=='Wardrobe' else 1
                if not supports:
                    height=0
                assert root['extras']['modelId']==PREFIX+family+('Inset' if inset else 'RaisedDeck' if supports else ''),(u,supports,root['extras']['modelId'])
                x,y,yaw=row['world']
                assert abs(yaw)<1e-6 and np.allclose(root['translation'],[x,0,-y],atol=1e-6,rtol=0)
                body=solids[u]
                assert abs(body[:,0,1].min()-(0 if inset else height))<1e-6
                samples=check(art,row['sprite'],'normal' if family=='Medical' else 'base',0,height,root,trace,width)
                missing=[]
                overlaps={}
                gaps={}
                for peer in row['neighbors']:
                    k=peer['uid']
                    if k not in solids:
                        missing.append(peer)
                        continue
                    other=solids[k]
                    span=np.minimum(body[:,None,1],other[None,:,1])-np.maximum(body[:,None,0],other[None,:,0])
                    if (span>1e-6).all(axis=2).any():
                        overlaps[k]=peer['prototype']
                    if peer['delta']==[0,0] or k in supports:
                        gaps[k]=round(float(-span.min(axis=2).max()),6)
                    if k in supports:
                        bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-other[None,:,1,1])<1e-6)
                        assert bearing.any(),(u,k)
                assert set(supports)<=gaps.keys()
                checks.append(dict(path=path,uid=u,mode=mode,samples=samples,clearances=gaps,
                                   height=height,missing=missing,overlaps=overlaps))
    assert len(checks)==70
    assert sum(r['height']>0 for r in checks)==10
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-colmartech-service-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')
    assert not any(r['overlaps'] for r in checks)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
