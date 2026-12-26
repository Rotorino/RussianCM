"""Check underside prints from below, with the complete saved lower deck in view."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check_motion(folder,path,mode,points):
    motion=[]
    for step in range(6):
        f=folder/f'{path.stem}-{step}-{mode}.glb'
        nodes,trace=placed_meshes(f)
        triangles=bounds(f.read_bytes(),triangles=True)
        samples=0
        for uid,b in triangles.items():
            if b[:,:,1].max()<=2.720001:
                continue
            low=b.min(axis=(0,1))[[0,2]]
            high=b.max(axis=(0,1))[[0,2]]
            inside=points[((points>=low)&(points<=high)).all(axis=1)]
            if not len(inside):
                continue
            off=np.array(nodes[uid]['translation'])
            height,_=trace(nodes[uid],inside-off[[0,2]],highest=True)
            assert not (height+off[1]>2.720001).any(),(path,mode,step,uid)
            samples+=len(inside)
        motion.append(samples)
    assert motion[2] and motion[5]
    return motion


def main(out):
    rows=json.loads((GENERATED/'architecture-mohawk-lower-context.json').read_bytes())['placements']
    checks=[]
    art=Sources()
    for row in rows:
        path=Path(row['path'])
        uid=row['uid']
        stock=np.array(art.frame(row['sprite'],'belly'))
        mask=stock[:,:,3]>0
        # Include edge holes alongside the ink. Avoid the cuboid triangle diagonal.
        y,x=np.where(mask|np.roll(mask,1,axis=0)|np.roll(mask,1,axis=1))
        points=np.c_[(x-271.48)/32,(y-383.5)/32]
        for mode in ('region','whole'):
            f=out/f'{path.stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            node=nodes[uid]
            assert np.allclose(node['translation'],[.5,0,0],atol=.000001),node['translation']
            hits=[]
            depth,paint=trace(node,points,underside=True,lowest=True,fragments=hits)
            ink=mask[y,x]
            assert np.array_equal(np.isfinite(depth),ink)
            assert np.allclose(depth[ink],2.72)
            assert np.array_equal(paint[ink],stock[mask])
            assert all(np.allclose(alpha,150/255,atol=.000001) for _,_,alpha in hits) and hits
            solids=bounds(f.read_bytes())
            body=solids[uid]
            gaps={}
            for k,b in solids.items():
                if k==uid:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-.000001,(path,uid,k,gap)
                gaps[k]=round(float(gap),6)
            motion=check_motion(out.parent/'cmu-architecture-lower-case-drafts',path,mode,
                                np.c_[.5+(x[ink]-271.5)/32,(y[ink]-383.5)/32])
            checks.append(dict(rampEdgeSamples=motion,path=row['path'],uid=uid,model=node['extras']['modelId'],mode=mode,
                               samples=len(x),painted=int(ink.sum()),gaps=gaps,
                               missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==8
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-mohawk-belly-review.json').write_text(
        json.dumps(dict(placements=checks,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
