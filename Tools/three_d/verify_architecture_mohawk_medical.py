"""Sample the NanoMed overlay frames and measure each cabin bay in both mesh paths."""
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


from PIL import Image


def project(node,trace,art,m,state,index=0,yaw=0):
    src=m['referenceRsi']
    image=art.frame(src,'off')
    if state!='off':
        image=Image.alpha_composite(image,art.frame(src,state,0,index))
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    u=(x-15.5)/32
    height=1+(22.5-y)/26
    _,paint=trace(node,np.c_[-u if yaw==-90 else u,height],
                  front=yaw==0,side=yaw!=0,highest=yaw!=-90,lowest=yaw==-90)
    assert np.array_equal(paint,stock[y,x]),(m['id'],state,index,np.count_nonzero(np.any(paint!=stock[y,x],axis=1)))
    return len(x)


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_medical.yml')
            for m in group if m['type']=='cmu3DModel'}
    refs={ref:m for m in models.values() for ref in m['sourcePrototypes']}
    art=Sources()
    checks=[]
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    walls={79:50,255:283,192:190,167:165}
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
            assert yaw==0 and np.allclose(node['translation'],[x,0,-y],rtol=0,atol=.000001)
            count=project(node,trace,art,m,m['referenceState'],yaw=m['yawOffset'])
            body=solids[uid]
            assert abs(body[:,0,1].min()-1)<.000001
            gaps={}
            for k,b in solids.items():
                if k==uid:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-.000001,(path,uid,k,gap)
                gaps[k]=round(float(gap),6)
            assert gaps[walls[uid]]==0,(path,uid,gaps)
            checks.append(dict(path=row['path'],uid=uid,model=m['id'],mode=mode,pixels=count,gaps=gaps,
                               missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==32
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    frames=[]
    for name,m in models.items():
        for state,pose in m['spriteStates'].items():
            delays=pose['delays']
            for i,dt in enumerate(delays):
                time=sum(delays[:i])+dt/2
                opts=dict(animation=state,seconds=time) if len(delays)>1 else dict(scene_name=state)
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                count=project(nodes[None],trace,art,m,state,i)
                frames.append(dict(model=name,state=state,frame=i,time=time,pixels=count))
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-mohawk-medical-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
