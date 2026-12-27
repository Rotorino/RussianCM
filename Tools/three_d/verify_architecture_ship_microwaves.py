"""Trace original microwave layers, powered indicators and each supported worktop."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_microwaves import ID,SRC,REF,MASKS
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image,lit,broken=False):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    z=(26.5-y)/40
    if broken:
        z=np.where(y>=24,(27.5-y)*.075/4,z)
    points=np.c_[(x-15.5)/40,z]
    _,paint=trace(node,points,highest=True,front=True)
    assert np.array_equal(paint,stock[y,x])
    _,bright=trace(node,points,highest=True,front=True,unlit_only=True)
    expected=np.array(lit)[y,x]
    expected[expected[:,3]==0]=0
    assert np.array_equal(bright,expected)
    return dict(samples=len(y),unlit=int(np.count_nonzero(expected[:,3])))


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-microwaves'
    survey=json.loads((GENERATED/'architecture-ship-galley.json').read_bytes())
    art=Sources()
    frames={}
    for state in ('mw0','mw','mwb',*MASKS):
        nodes,trace=placed_meshes(out/(ID+'.glb'),standalone=True,scene_name=state)
        image=art.frame(SRC,state)
        light=image if state in MASKS and MASKS[state]!=2 else Image.new('RGBA',image.size)
        frames[state]=check(nodes[None],trace,image,light,state=='mwb')
    checks=[]
    light=art.frame(SRC,'mw_unlit')
    saved=Image.alpha_composite(art.frame(SRC,'mw0'),light)
    for mode in ('region','whole'):
        for row in survey['placements']:
            if row['prototype']!=REF:
                continue
            path=row['path']
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            u=row['uid']
            x,y,yaw=row['world']
            node=nodes[u]
            assert node['extras']['modelId']==ID
            support,=[n['uid'] for n in row['neighbors'] if 'Table' in n['prototype'] and n['delta']==[0,0]]
            assert np.allclose(node['translation'][::2],[x,-y]),node['translation']
            check(node,trace,saved,light)
            body=solids[u]
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                if round(gap,6)<1:
                    gaps[k]=round(gap,6)
            assert 0<=gaps[support]<=.002001
            checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,support=support,height=node['translation'][1],
                missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==10 and [r|{'mode':'whole'} for r in checks[:5]]==checks[5:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-microwaves-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
