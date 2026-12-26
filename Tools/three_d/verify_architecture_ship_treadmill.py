"""Check Bush console registration, rear belt, and handle coverage at all three saved sites."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_treadmill import REF, layers
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def project(node,trace,art,running,i):
    rear,front,handles=layers(art,running,i)
    stock=Image.new('RGBA',(64,32))
    stock.paste(rear)
    stock.paste(Image.alpha_composite(front,handles),(32,0))
    stock=np.asarray(stock)
    y,x=np.where(stock[:,:,3]>0)
    z=np.where(y>=16,(31.5-y)/96,1/6+(15.5-y)/15)
    depth,paint=trace(node,np.c_[(x-47.5)/32,z],front=True,highest=True)
    assert np.array_equal(paint,stock[y,x]),np.count_nonzero(np.any(paint!=stock[y,x],axis=1))
    hy,hx=np.where(np.asarray(handles)[:,:,3]>0)
    assert np.count_nonzero(np.isclose(depth,.415))==len(hx)
    return dict(running=running,frame=i,rear=int(np.sum(x<32)),front=int(np.sum(x>=32)),handles=len(hy))


def main(out):
    art=Sources()
    rows=json.loads((GENERATED/'architecture-ship-gym.json').read_bytes())['placements']
    rows=[r for r in rows if r['prototype']==REF]
    assert len(rows)==3
    name='CMU3DShipTreadmillEast'
    frames=[]
    for running,i in ((False,0),(True,0),(True,1)):
        opts=dict(animation='console_on',seconds=.18*(i+.5)) if running else dict(scene_name='console_off')
        nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
        frames.append(project(nodes[None],trace,art,running,i))
    checks=[]
    for mode in ('region','whole'):
        f=out/f"{Path(rows[0]['path']).stem}-{mode}.glb"
        nodes,trace=placed_meshes(f)
        solids=bounds(f.read_bytes())
        for row in rows:
            uid=row['uid']
            node=nodes[uid]
            x,y,_=row['world']
            assert node['extras']['modelId']==name and np.allclose(node['translation'],[x,0,-y])
            assert abs(node.get('rotation',[0,0,0,1])[1])<.000001
            assert project(node,trace,art,False,0)==frames[0]
            body=solids[uid]
            assert abs(body[:,0,1].min())<.000001 and np.isclose(body[:,0,0].min(),x-.5-13/32)
            gaps={}
            for k,b in solids.items():
                if k==uid:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-.000001,(uid,k,gap)
                gaps[k]=round(float(gap),6)
            checks.append(dict(path=row['path'],uid=uid,mode=mode,model=name,gaps=gaps,
                               missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert [r|{'mode':'whole'} for r in checks[:3]]==checks[3:]
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-ship-treadmill-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
