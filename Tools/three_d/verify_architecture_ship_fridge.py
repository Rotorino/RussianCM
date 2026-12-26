"""Trace the chemistry cabinet and test the whole swept shutter strip in both exports."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_fridge import ID,SRC,REF
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    _,paint=trace(node,np.c_[(x-15.5)*.028,(31.5-y)/23],highest=True,front=True)
    assert np.array_equal(paint,stock[y,x])
    return len(y)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-fridge'
    survey=json.loads((GENERATED/'architecture-ship-galley.json').read_bytes())
    row,=[r for r in survey['placements'] if r['prototype']==REF]
    path=row['path']
    assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
    art=Sources()
    frames={}
    off=art.frame(SRC,'off')
    panel=art.frame(SRC,'panel')
    on=off
    for layer in ('smartfridge','smartfridge_open','smartfridge_door'):
        on=Image.alpha_composite(on,art.frame(SRC,layer))
    checks=[]
    for folder in (out,out/'open'):
        for name,image in [('off',off),('panel',panel),('smartfridge',on)]:
            nodes,trace=placed_meshes(folder/(ID+'.glb'),standalone=True,scene_name=name)
            frames[name]=check(nodes[None],trace,image)
        for mode in ('region','whole'):
            p=folder/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            u=row['uid']
            x,y,yaw=row['world']
            node=nodes[u]
            assert node['extras']['modelId']==ID
            assert np.allclose(node['translation'],[x,0,-y]),node['translation']
            check(node,trace,Image.alpha_composite(off,panel))
            body=solids[u]
            assert abs(body[:,0,1].min())<1e-6
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                if round(gap,6)<1:
                    gaps[k]=round(gap,6)
            # Include the guides and headbox too. Vertical travel cannot bridge this depth gap.
            strip=float(solids[26149][:,0,2].min()-body[:,1,2].max())
            assert strip>0
            shutter=nodes[26149]['extras']['modelId']
            existing=[]
            for window,guide in ((17333,26148),(17329,26150)):
                a,b=solids[window],solids[guide]
                span=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
                existing.append(dict(window=window,shutter=guide,penetration=round(float(span.min(axis=2).max()),6)))
            checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,shutter=shutter,sweptGap=round(strip,6),
                priorWindowShutter=existing,
                missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len({r['shutter'] for r in checks})==2
    assert all(a|{'mode':'whole'}==b for a,b in zip(checks[::2],checks[1::2]))
    hashes={p.relative_to(out).as_posix():sha256(p.read_bytes()).hexdigest() for p in out.rglob('*.glb')}
    (GENERATED/'architecture-ship-fridge-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
