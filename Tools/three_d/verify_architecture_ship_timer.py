"""Check timer faces and wall contact in all four orientations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image,yaw):
    source=np.asarray(image)
    y,x=np.where(source[:,:,3]>0)
    quarter=round(yaw/(np.pi/2))%4
    sign=1 if quarter in (0,1) else -1
    xy=np.c_[sign*(x-15.5)/32,2.08+(10.5-y)*.0234375]
    depth,paint=trace(node,xy,side=quarter%2==1,front=quarter%2==0,highest=sign==1,lowest=sign==-1)
    assert np.array_equal(paint,source[y,x]),(yaw,np.count_nonzero(np.any(paint!=source[y,x],axis=1)))
    assert np.isclose((sign*depth).min(),.494)
    return len(x)


def main(out):
    art=Sources()
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_ship_timer.yml')
            for m in group if m['type']=='cmu3DModel'}
    rows=json.loads((GENERATED/'architecture-ship-clocks.json').read_bytes())['placements']
    rows=[r for r in rows if r['prototype']=='BrigTimer']
    counts={}
    for name,m in models.items():
        nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True)
        counts[name]=check(nodes[None],trace,art.frame(m['referenceRsi'],m['referenceState']),False)
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for row in rows:
                if row['path']!=path:
                    continue
                uid=row['uid']
                node=nodes[uid]
                name=node['extras']['modelId']
                m=models[name]
                assert row['prototype'] in m['sourcePrototypes']
                x,y,yaw=row['world']
                assert np.allclose(node['translation'],[x,0,-y],atol=.000001)
                assert check(node,trace,art.frame(m['referenceRsi'],m['referenceState']),yaw)==counts[name]
                body=solids[uid]
                assert np.isclose(body[:,0,1].min(),1.8925)
                gaps={}
                for k,b in solids.items():
                    if k==uid:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=-span.min(axis=2).max()
                    assert gap>=-.000001,(path,uid,k,gap)
                    gaps[k]=round(float(gap),6)
                wall,=[v['uid'] for v in row['neighbors'] if v['delta']==[0,0] and 'Wall' in v['prototype']]
                assert gaps[wall]==0,(path,uid,wall,gaps)
                # Project the surrounding solids along the face normal for one tile.
                image=np.asarray(art.frame(m['referenceRsi'],m['referenceState']))
                py,px=np.where(image[:,:,3]>0)
                u=(px-15.5)/32
                z=2.08+(10.5-py)*.0234375
                normal=np.array([np.sin(yaw),0,np.cos(yaw)])
                tangent=np.array([np.cos(yaw),0,-np.sin(yaw)])
                hidden=np.zeros(len(u),bool)
                blockers={}
                for k,boxes in solids.items():
                    if k in (wall,uid):
                        continue
                    relative=boxes-node['translation']
                    ahead=relative@normal
                    side=relative@tangent
                    within=(ahead.max(axis=1)>.498001)&(ahead.min(axis=1)<1.498)
                    blocked=np.zeros(len(u),bool)
                    for i in np.where(within)[0]:
                        blocked|=((side[i].min()<=u)&(u<=side[i].max())&
                                  (boxes[i,0,1]<=z)&(z<=boxes[i,1,1]))
                    if blocked.any():
                        blockers[k]=int(blocked.sum())
                        hidden|=blocked
                checks.append(dict(visiblePixels=int((~hidden).sum()),blockers=blockers,wall=wall,path=path,uid=uid,model=name,mode=mode,gaps=gaps,
                                   missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==32
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-ship-timer-review.json').write_text(
        json.dumps(dict(placements=checks,pixels=counts,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
