"""Sample the cockpit fascia frames and measure each cabin bay in both mesh paths."""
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


def project(node,trace,image):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    l,t,r,b=image.getbbox()
    depth,paint=trace(node,np.c_[(x+.5-(l+r)/2)/38,.41+(b-y-.32)/39],highest=True,front=True)
    assert np.array_equal(paint,stock[y,x]),np.count_nonzero(np.any(paint!=stock[y,x],axis=1))
    assert np.allclose(depth,np.where(y<t+6,.105,np.where(y<b-9,.134,.18)),atol=.000001)
    return len(x)


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_flight_deck.yml')
            for m in group if m['type']=='cmu3DModel'}
    refs={ref:m for m in models.values() for ref in m['sourcePrototypes']}
    art=Sources()
    checks=[]
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    from placement import vector
    seats={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_seats.yml')
           for m in group if m['type']=='cmu3DModel'}
    for row in rows:
        if row['prototype'] not in refs:
            continue
        m=refs[row['prototype']]
        state=m['referenceState']
        uid=row['uid']
        x,y,yaw=row['world']
        for mode in ('region','whole'):
            path=Path(row['path'])
            f=out/f'{path.stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            node=nodes[uid]
            assert node['extras']['modelId']==m['id']
            assert yaw==0 and np.allclose(node['translation'],[x,0,-y-.32],rtol=0,atol=.000001)
            count=project(node,trace,art.frame(m['referenceRsi'],state))
            body=solids[uid]
            assert sum(abs(body[:,0,1])<.000001)==1
            gaps={}
            for k,b in solids.items():
                if k==uid:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-.000001,(path,uid,k,gap)
                gaps[k]=round(float(gap),6)
            nose=(104,129,154) if path.stem.startswith('midway') else (122,151,178)
            assert min(gaps[k] for k in nose)==0
            for k in ((927,936) if path.stem.startswith('midway') else (124,180)):
                seat=nodes[k]
                profile=seats[seat['extras']['modelId']]
                for key,pose in profile['spriteStates'].items():
                    xyz=np.array([[vector(p['min']),vector(p['max'])] for p in pose['frames'][0]['parts']])
                    b=xyz[:,:,[0,2,1]].copy()
                    b[:,:,2]=-xyz[:,::-1,1]
                    b+=seat['translation']
                    if key==profile['referenceState']:
                        def ordered(boxes):
                            return sorted(map(tuple,np.round(boxes.reshape(-1,6),6)))
                        assert ordered(b)==ordered(solids[k]),(path,mode,k)
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=-span.min(axis=2).max()
                    assert gap>0,(path,uid,k,key,gap)
                    gaps[f'{k}-{key}']=round(float(gap),6)
            checks.append(dict(path=row['path'],uid=uid,model=m['id'],mode=mode,pixels=count,gaps=gaps,
                               missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==48
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    frames=[]
    for name,m in models.items():
        state=m["referenceState"]
        delays=m['spriteStates'][state]['delays']
        assert len(delays)==3
        for i,dt in enumerate(delays):
            time=sum(delays[:i])+dt/2
            nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,animation=state,seconds=time)
            count=project(nodes[None],trace,art.frame(m['referenceRsi'],state,0,i))
            frames.append(dict(model=name,frame=i,time=time,pixels=count))
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-mohawk-flight-deck-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
