"""Check moving clock hands and tail, offset mounts and the exposed room face."""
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
    xy=np.c_[sign*(x-15.5)/32,1.80+(15.5-y)/32]
    depth,paint=trace(node,xy,side=quarter%2==1,front=quarter%2==0,highest=sign==1,lowest=sign==-1)
    assert np.array_equal(paint,source[y,x]),(yaw,np.count_nonzero(np.any(paint!=source[y,x],axis=1)))
    assert np.isfinite(depth).all()
    return len(x)


def main(out):
    art=Sources()
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_ship_clock.yml')
            for m in group if m['type']=='cmu3DModel'}
    rows=json.loads((GENERATED/'architecture-ship-clocks.json').read_bytes())['placements']
    rows=[r for r in rows if r['prototype']=='RMCCatClock']
    counts={}
    for name,m in models.items():
        for state,pose in m['spriteStates'].items():
            delays=pose['delays']
            for i,dt in enumerate(delays):
                opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                counts[state,i]=check(nodes[None],trace,art.frame(m['referenceRsi'],state,0,i),0)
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
                rotation=node.get('rotation',[0,0,0,1])
                yaw=2*np.arctan2(rotation[1],rotation[3])
                assert abs(np.sin(2*yaw))<.000001
                assert np.linalg.norm(np.array(node['translation'])-[x,0,-y])<1.1
                assert check(node,trace,art.frame(m['referenceRsi'],m['referenceState']),yaw)==counts[m['referenceState'],0]
                body=solids[uid]

                gaps={}
                for k,b in solids.items():
                    if k==uid:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=-span.min(axis=2).max()
                    assert gap>=-.000001,(path,uid,k,gap)
                    gaps[k]=round(float(gap),6)
                target=np.array([-1,0] if 'Sprite' in row['components'] else [0,0])
                wall,=[v['uid'] for v in row['neighbors'] if 'Wall' in v['prototype'] and
                       np.max(np.abs(np.array(v['delta'])-target))<.5]
                assert gaps[wall]==0,(path,uid,wall,gaps)
                # Project the surrounding solids along the face normal for one tile.
                image=np.asarray(art.frame(m['referenceRsi'],m['referenceState']))
                py,px=np.where(image[:,:,3]>0)
                u=(px-15.5)/32
                z=1.80+(15.5-py)/32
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
                    within=(ahead.max(axis=1)>.570001)&(ahead.min(axis=1)<1.498)
                    blocked=np.zeros(len(u),bool)
                    for i in np.where(within)[0]:
                        blocked|=((side[i].min()<=u)&(u<=side[i].max())&
                                  (boxes[i,0,1]<=z)&(z<=boxes[i,1,1]))
                    if blocked.any():
                        blockers[k]=int(blocked.sum())
                        hidden|=blocked
                checks.append(dict(visiblePixels=int((~hidden).sum()),blockers=blockers,wall=wall,path=path,uid=uid,model=name,mode=mode,gaps=gaps,
                                   missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==30
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-ship-clock-review.json').write_text(
        json.dumps(dict(placements=checks,pixels={f"{state}/{i}":n for (state,i),n in counts.items()},exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
