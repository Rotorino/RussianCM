"""Sample the 48 chart frames and measure each cabin bay in both mesh paths."""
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
    height,paint=trace(node,np.c_[(x-31.5)/43,(y-52)/42],highest=True)
    assert np.array_equal(paint,stock[y,x]),np.count_nonzero(np.any(paint!=stock[y,x],axis=1))
    assert np.allclose(height,np.where((x>=21)&(x<43),.842,.87),atol=.000001)
    return len(x)


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_maps.yml')
            for m in group if m['type']=='cmu3DModel'}
    refs={ref:m for m in models.values() for ref in m['sourcePrototypes']}
    art=Sources()
    checks=[]
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    state='omaha_map'
    for row in rows:
        if row['prototype'] not in refs:
            continue
        m=refs[row['prototype']]
        uid=row['uid']
        x,y,yaw=row['world']
        for mode in ('region','whole'):
            path=Path(row['path'])
            f=out/f'{path.stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            node=nodes[uid]
            assert node['extras']['modelId']==m['id']
            assert yaw==0 and np.allclose(node['translation'],[x,0,-y-.5],rtol=0,atol=.000001)
            count=project(node,trace,art.frame(m['referenceRsi'],state))
            body=solids[uid]
            assert sum(abs(body[:,0,1])<.000001)==4
            gaps={}
            for k,b in solids.items():
                if k==uid:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-.000001,(path,uid,k,gap)
                gaps[k]=round(float(gap),6)
            checks.append(dict(path=row['path'],uid=uid,model=m['id'],mode=mode,pixels=count,gaps=gaps,
                               missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==16
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    frames=[]
    for name,m in models.items():
        delays=m['spriteStates'][state]['delays']
        assert len(delays)==48
        for i,dt in enumerate(delays):
            time=sum(delays[:i])+dt/2
            nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,animation=state,seconds=time)
            count=project(nodes[None],trace,art.frame(m['referenceRsi'],state,0,i))
            frames.append(dict(model=name,frame=i,time=time,pixels=count))
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-mohawk-maps-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
