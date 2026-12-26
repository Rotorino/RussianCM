"""Compare each displayed cabinet pixel and every saved cabinet placement."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_vendors import UNITS,FOLDER
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image,mask):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    xy=np.c_[(x-15.5)/32,(image.getbbox()[3]-.5-y)/24]
    _,paint=trace(node,xy,front=True,highest=True)
    assert np.array_equal(paint,stock[y,x]),np.count_nonzero(paint!=stock[y,x])
    _,lit=trace(node,xy,front=True,highest=True,unlit_only=True)
    expected=stock[y,x].copy()
    expected[np.asarray(mask)[y,x,3]==0]=0
    assert np.array_equal(lit,expected)
    return dict(samples=len(y),lit=int(np.count_nonzero(lit[:,3])))


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-vendors'
    survey=json.loads((GENERATED/'architecture-ship-vendors.json').read_bytes())
    art=Sources()
    frames={}
    saved={}
    for ref,(name,file,lit) in UNITS.items():
        src=FOLDER+file+'.rsi'
        shell=art.frame(src,'off')
        blank=Image.new('RGBA',shell.size)
        for entry in art.metadata[src]['states']:
            state=entry['name']
            if state not in ('off','normal-unshaded'):
                continue
            delays=entry.get('delays',[[1]])[0]
            for i,dt in enumerate(delays):
                opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                overlay=art.frame(src,state,0,i) if state!='off' else blank
                sample=Image.alpha_composite(shell,overlay),overlay if lit else blank
                frames[f'{name}/{state}/{i}']=check(nodes[None],trace,*sample)
                if state=='normal-unshaded' and not i:
                    saved[name]=sample
    checks=[]
    for mode in ('region','whole'):
        for path in sorted(survey['sources']):
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            for row in survey['placements']:
                if row['path']!=path:
                    continue
                u=row['uid']
                x,y,yaw=row['world']
                node=nodes[u]
                name=UNITS[row['prototype']][0]
                assert node['extras']['modelId']==name
                assert np.allclose(node['translation'],[x,0,-y]),node['translation']
                check(node,trace,*saved[name])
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
                hidden=json.loads((out/(Path(path).stem+'-hidden.json')).read_bytes())
                if u==1795:
                    assert any(row['id']==5532 for row in hidden)
                checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,hidden=hidden,
                    missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==38 and [r|{'mode':'whole'} for r in checks[:19]]==checks[19:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-vendors-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
