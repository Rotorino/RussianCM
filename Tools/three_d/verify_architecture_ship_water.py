"""Read cart silhouettes, tint factors and each gauge mask on the saved landings."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct

import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_water import SRC,STATE,ID,LEVEL
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    _,paint=trace(node,np.c_[(x-15.5)/48,(31.5-y)/26],front=True,highest=True)
    assert np.array_equal(paint,stock[y,x])
    return len(y)


def gauge_tint(raw):
    length,=struct.unpack_from('<I',raw,12)
    doc=json.loads(raw[20:20+length])
    rgb=np.array([0,100,200])/255
    linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    assert any(np.allclose(m['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[:3],linear,atol=1e-6)
               for m in doc['materials'])


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-water'
    survey=json.loads((GENERATED/'architecture-ship-power-water.json').read_bytes())
    selected=[r for r in survey['placements'] if r['prototype']=='WaterTankHighCapacity']
    art=Sources()
    frames={}
    for i in range(1,8):
        key=f'{STATE}-{i}'
        nodes,trace=placed_meshes(out/(LEVEL+'.glb'),standalone=True,scene_name=key)
        mask=art.frame(SRC,key)
        frames[key]=check(nodes[None],trace,mask)
    image=Image.alpha_composite(art.frame(SRC,STATE),mask)
    gauge_tint((out/(ID+'.glb')).read_bytes())
    nodes,trace=placed_meshes(out/(ID+'.glb'),standalone=True)
    frames[STATE]=check(nodes[None],trace,image)
    checks=[]
    for mode in ('region','whole'):
        for row in selected:
            path=row['path']
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            raw=p.read_bytes()
            gauge_tint(raw)
            solids=bounds(raw)
            u=row['uid']
            node=nodes[u]
            x,y,_=row['world']
            assert node['extras']['modelId']==ID and np.allclose(node['translation'],[x,0,-y]),node['translation']
            check(node,trace,image)
            body=solids[u]
            assert abs(body[:,0,1].min())<1e-6
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                if round(gap,6)<1:
                    gaps[k]=round(gap,6)
            for n in row['neighbors']:
                if n['delta']==[0,0] and n['prototype'].startswith('CMPlatform'):
                    assert n['uid'] in gaps,(u,n)
            checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,
                missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==12 and [r|{'mode':'whole'} for r in checks[:6]]==checks[6:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-water-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
