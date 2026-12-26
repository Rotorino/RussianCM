"""Exercise all saved bench, weight and bag poses in the Bush gym."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from placement import vector
from verify_architecture_colmartech_clothing import bounds
from author_architecture_ship_gym import CASES


def check_face(node,trace,image,name):
    stock=np.array(image)
    y,x=np.where(stock[:,:,3]>0)
    z=2.75-(y+.5)/14 if name.endswith('Bag') else (31.5-y)/(20 if name.endswith('Bench') else 16)
    _,paint=trace(node,np.c_[(x-15.5)/32,z],front=True,highest=True)
    assert np.array_equal(paint,stock[y,x])


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_ship_gym.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for name,model in models.items():
        for state,pose in model['spriteStates'].items():
            delays=pose['delays']
            for i,dt in enumerate(delays):
                opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                image=art.frame(model['referenceRsi'],state,0,i)
                check_face(nodes[None],trace,image,name)
                frames.append(dict(model=name,state=state,index=i,pixels=int(np.count_nonzero(np.array(image)[:,:,3]))))
    rows=json.loads((GENERATED/'architecture-ship-gym.json').read_bytes())['placements']
    rows=[r for r in rows if r['prototype'] in CASES]
    assert len(rows)==11
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in rows:
                if r['path']!=path:
                    continue
                u=r['uid']
                n=nodes[u]
                m=models[n['extras']['modelId']]
                x,y,_=r['world']
                assert np.allclose(n['translation'],[x,0,-y],rtol=0,atol=1e-6)
                assert abs(n.get('rotation',[0,0,0,1])[1])<1e-6
                check_face(n,trace,art.frame(r['sprite'],m['referenceState']),m['id'])
                gaps={}
                for state,pose in m['spriteStates'].items():
                    for i,frame in enumerate(pose['frames']):
                        if state==m['referenceState']:
                            body=solids[u]
                        else:
                            xyz=np.array([[vector(p['min']),vector(p['max'])] for p in frame['parts']])
                            body=xyz[:,:,[0,2,1]].copy()
                            body[:,:,2]=-xyz[:,::-1,1]
                            body+=n['translation']
                        if m['id'].endswith('Bag'):
                            assert abs(body[:,1,1].max()-2.75)<1e-6
                        else:
                            assert abs(body[:,0,1].min())<1e-6
                        gaps[f'{state}/{i}']={}
                        for k,b in solids.items():
                            if k==u:
                                continue
                            span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                            gap=-span.min(axis=2).max()
                            assert gap>=-1e-6,(path,u,state,k,gap)
                            gaps[f'{state}/{i}'][k]=round(float(gap),6)
                checks.append(dict(path=path,uid=u,model=m['id'],mode=mode,gaps=gaps,
                                   missing=[v for v in r['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==22 and len(frames)==19
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-ship-gym-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
