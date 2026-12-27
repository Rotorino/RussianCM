"""Stock panel coverage, illumination and floor contacts from actual GLB samples."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_mixers import FOLDER, UNITS
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,stock,mask):
    stock=np.array(stock)
    y,x=np.where(stock[:,:,3]>0)
    xy=np.c_[(x-15.5)/32,(31.5-y)/20]
    _,paint=trace(node,xy,front=True,highest=True)
    assert np.array_equal(paint,stock[y,x])
    _,lit=trace(node,xy,front=True,highest=True,unlit_only=True)
    assert np.array_equal(lit,np.array(mask)[y,x])
    return dict(samples=len(y),lit=int(np.count_nonzero(lit[:,3])))


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-mixers'
    doc=json.loads((GENERATED/'architecture-ship-mixers.json').read_bytes())
    art=Sources()
    frames={}
    powered={}
    for name,file,base,screen in UNITS.values():
        src=FOLDER+file+'.rsi'
        shell=art.frame(src,base)
        overlay=art.frame(src,screen)
        powered[name]=(Image.alpha_composite(shell,overlay),overlay)
        for state in (base,screen):
            nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,scene_name=state)
            image,mask=powered[name] if state==screen else (shell,Image.new('RGBA',shell.size))
            frames[state]=check(nodes[None],trace,image,mask)
    checks=[]
    for mode in ('region','whole'):
        for path,digest in sorted(doc['sources'].items()):
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==digest
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            for row in doc['placements']:
                if row['path']!=path:
                    continue
                u=row['uid']
                name=UNITS[row['prototype']][0]
                node=nodes[u]
                x,y,yaw=row['world']
                assert node['extras']['modelId']==name and np.allclose(node['translation'],[x,0,-y])
                assert np.isclose(node['extras']['sourceYaw'],yaw) and abs(node['extras']['renderYaw'])<1e-6
                check(node,trace,*powered[name])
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
                checks.append(dict(path=path,mode=mode,uid=u,savedYaw=yaw,gaps=gaps,
                                  missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==20 and [r|{'mode':'whole'} for r in checks[:10]]==checks[10:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-mixers-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
