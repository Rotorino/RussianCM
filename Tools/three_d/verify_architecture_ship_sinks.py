"""Check each stock plan, both placements under the mirrors and the offset Solaris wall."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_sinks import IDS,SRC,REF
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    _,paint=trace(node,np.c_[(x-15.5)/32,(y-15.5)/32],highest=True)
    assert np.array_equal(paint,stock[y,x])
    return len(y)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-sinks'
    survey=json.loads((GENERATED/'architecture-ship-galley.json').read_bytes())
    art=Sources()
    frames={}
    for d,name in enumerate(IDS):
        for state in ('sink','sink-fill-1'):
            nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,scene_name=state)
            frames[f'{name}/{state}']=check(nodes[None],trace,art.frame(SRC,state,d))
    checks=[]
    for mode in ('region','whole'):
        for row in survey['placements']:
            if row['prototype']!=REF:
                continue
            path=row['path']
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            u=row['uid']
            x,y,yaw=row['world']
            node=nodes[u]
            d=1 if u==55044 else 0
            assert node['extras']['modelId']==IDS[d]
            assert np.allclose(node['translation'],[x,0,-y]),node['translation']
            check(node,trace,art.frame(SRC,'sink',d))
            wall,=[n['uid'] for n in row['neighbors'] if 'Wall' in n['prototype']
                   and abs(n['delta'][0])<.1 and n['delta'][1]==1-2*d]
            body=solids[u]
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                if round(gap,6)<1:
                    gaps[k]=round(gap,6)
            assert abs(gaps[wall])<1e-6
            mirrors=[n['uid'] for n in row['neighbors'] if n['prototype']=='RMCMirror' and n['delta']==[0,1]]
            if d==0:
                assert len(mirrors)==1 and gaps[mirrors[0]]>0
            checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,wall=wall,mirrors=mirrors,
                missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==6 and [r|{'mode':'whole'} for r in checks[:3]]==checks[3:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-sinks-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
