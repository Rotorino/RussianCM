"""Require flush Bush wall contacts in both saved and fixed presentations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def main(out):
    poses={}
    for folder,state in [(out,'Sweep'),(out/'fixed','Fixed')]:
        checks=[]
        for mode in ('region','whole'):
            f=folder/f'USSBushMultiZ0-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for u,wall,face in [(5901,1386,'South'),(5902,1369,'West'),(5903,1262,'North')]:
                node=nodes[u]
                assert node['extras']['modelId']=='CMU3DMapShipCamera'+state+face
                body=solids[u]
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=float(-span.min(axis=2).max())
                    assert gap>=-3e-6,(k,gap)
                    if k==wall:
                        assert abs(gap)<3e-6 and np.any(((span>1e-4).sum(axis=2)==2)&(span.min(axis=2)>-3e-6))
                        checks.append(dict(uid=u,wall=k,face=face,pivot=node['translation'],gap=round(gap,6)))
        assert len(checks)==6 and checks[:3]==checks[3:]
        poses[state]=checks[:3]
    assert [r['pivot'] for r in poses['Sweep']]==[r['pivot'] for r in poses['Fixed']]
    hashes={f.relative_to(out).as_posix():sha256(f.read_bytes()).hexdigest() for f in out.rglob('*.glb')}
    (GENERATED/'architecture-ship-bush-cameras-review.json').write_text(json.dumps(
        dict(poses=poses,exports=hashes,scope='Bush only. Inferred additional .022 tile setback. Fixed state simulated from source owner.'),
        indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
