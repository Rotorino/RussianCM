"""Check the actual two-layer pod artwork and the control/monitor/wall joints."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def main(out):
    rows=json.loads((GENERATED/'architecture-hunter-appliances.json').read_bytes())['placements']
    rows=[r for r in rows if 'RMCPodDoorButton' in r['prototype']]
    models={m['referencePrototype']:m for _,group in bm.model_files(
        bm.WORLD_SOURCE/'colony_architecture_hunter_pod_controls.yml') for m in group}
    art=Sources()
    frames=[]
    for m in models.values():
        source=m['referenceRsi']
        for name,keys in m['frameAnimations'].items():
            for i,key in enumerate(keys):
                time=(key['time']+keys[i+1]['time'])/2 if i+1<len(keys) else key['time']
                nodes,trace=placed_meshes(out/(m['id']+'.glb'),standalone=True,animation=name,seconds=time)
                image=art.frame(source,key['state'],frame=key['frame'])
                if key['unpowered']:
                    image=Image.alpha_composite(image,art.frame(source,'doorctrl-p'))
                stock=np.asarray(image)
                y,x=np.mgrid[14:20,11:20].reshape(2,-1)
                _,paint=trace(nodes[None],np.c_[(x-15.5)/32,1.46+(15.5-y)/32],front=True,highest=True)
                assert np.array_equal(paint,stock[y,x]),(name,time)
                frames.append(dict(model=m['id'],clip=name,seconds=time,pixels=len(x)))
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in rows:
                if r['path']!=path:
                    continue
                uid=r['uid']
                root=nodes[uid]
                m=models[r['prototype']]
                assert root['extras']['modelId']==m['id']
                assert np.isclose(root['extras']['renderYaw'],np.radians(m['yawOffset']))
                body=solids[uid]
                wall,=[n['uid'] for n in r['neighbors'] if 'WallTurfClosedWallHuntership' in n['prototype']
                       and sum(map(abs,n['delta']))==1]
                gaps={}
                for k,b in solids.items():
                    if k==uid:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(uid,k)
                    gap=-span.min(axis=2).max()
                    if gap<.06:
                        gaps[k]=round(float(gap),6)
                    if k==wall:
                        area=np.sort(span,axis=2)[:,:,1:].prod(axis=2)
                        assert (area[(span.min(axis=2)>=-1e-6)]>.05273).any()
                assert gaps[wall]==0
                checks.append(dict(path=path,uid=uid,mode=mode,wall=wall,gaps=gaps,
                                   missing=[n for n in r['neighbors'] if n['uid'] not in solids]))
    assert len(checks)==16
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-pod-controls-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
