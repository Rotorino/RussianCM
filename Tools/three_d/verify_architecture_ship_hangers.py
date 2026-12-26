"""Saved galley racks, including actual catwalk contacts and neighboring lights."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_hangers import ID,SRC,REF
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,frame):
    pixels=np.asarray(frame)
    y,x=np.where(pixels[:,:,3]>0)
    _,paint=trace(node,np.c_[(x-15.5)/32,(30.5-y)*.067],highest=True,front=True)
    assert np.array_equal(paint,pixels[y,x])
    return len(y)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-hangers'
    survey=json.loads((GENERATED/'architecture-ship-hangers.json').read_bytes())
    art=Sources()
    frames={}
    for state in ('spike','spikebloody'):
        nodes,trace=placed_meshes(out/(ID+'.glb'),standalone=True,scene_name=state)
        frames[state]=check(nodes[None],trace,art.frame(SRC,state))
    checks=[]
    for mode in ('region','whole'):
        for path,digest in survey['sources'].items():
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==digest
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            for row in survey['placements']:
                if row['path']!=path:
                    continue
                u=row['uid']
                assert row['prototype']==REF
                x,y,yaw=row['world']
                node=nodes[u]
                assert node['extras']['modelId']==ID
                under=[n['uid'] for n in row['neighbors'] if n['prototype']=='CMCatwalk' and n['delta']==[0,0]]
                lift=.031615 if under else 0
                assert np.allclose(node['translation'],[x,lift,-y]),node['translation']
                check(node,trace,art.frame(SRC,'spike'))
                body=solids[u]
                assert abs(body[:,0,1].min()-lift)<1e-6
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=float(-span.min(axis=2).max())
                    assert gap>=-1e-6,(u,k,gap)
                    if round(gap,6)<1:
                        gaps[k]=round(gap,6)
                for support in under:
                    assert gaps[support]==.002
                    feet=body[body[:,0,1]<lift+.00001]
                    assert len(feet)==2
                    for foot in feet:
                        top=max(bar[1,1] for bar in solids[support] if all(
                            bar[1,j]>foot[0,j] and bar[0,j]<foot[1,j] for j in (0,2)))
                        assert abs(foot[0,1]-top-.002)<1e-6
                checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,lift=lift,
                    missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==42 and [r|{'mode':'whole'} for r in checks[:21]]==checks[21:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-hangers-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
