"""Verify layered TV animation, saved bearings, wall trims and the Almayer table."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_televisions import SETS, TV, WALL, BANK
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
import build_models as bm


def check(node,trace,image,ref,d,yaw=0):
    stock=np.array(image)
    y,x=np.where(stock[:,:,3]>0)
    narrow=ref==BANK and d==2
    u=(x-14)/40 if narrow else (x+.5-image.width/2)/32
    z=(29/32 if ref==TV else 2.12)-(y+.5)/32
    c,s=round(np.cos(yaw)),round(np.sin(yaw))
    sign=s or c
    _,paint=trace(node,np.c_[sign*u,z],side=bool(s),front=bool(c),highest=sign>0,lowest=sign<0)
    assert np.array_equal(paint,stock[y,x]),(ref,d,yaw,np.any(paint!=stock[y,x],axis=1).sum())
    return len(y)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-televisions'
    doc=json.loads((GENERATED/'architecture-ship-displays.json').read_bytes())
    rows=[r for r in doc['placements'] if r['prototype'] in SETS]
    art=Sources()
    frames={}
    for ref,(names,src,base,screen) in SETS.items():
        for d,name in enumerate(names):
            shell=art.frame(src,base,d)
            for state in (base,screen):
                delays=next(s for s in art.metadata[src]['states'] if s['name']==state).get('delays',[[1]]*len(names))[d]
                for i,dt in enumerate(delays):
                    opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
                    nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                    stock=shell if state==base else Image.alpha_composite(shell,art.frame(src,state,d,i))
                    frames[f'{name}/{state}/{i}']=check(nodes[None],trace,stock,ref,d)
    assert len(frames)==21
    supports={21495:46082,21496:46085,50219:36040,50221:36044,4747:1588,24468:22893,6414:2852,17699:8866}
    checks=[]
    for mode in ('region','whole'):
        for path in sorted({r['path'] for r in rows}):
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==doc['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            for row in rows:
                if row['path']!=path:
                    continue
                u=row['uid']
                ref=row['prototype']
                names,src,base,screen=SETS[ref]
                node=nodes[u]
                x,y,yaw=row['world']
                d=2 if ref==BANK and yaw!=0 else 0
                shift=.102 if u in (50219,50221) else 0
                assert node['extras']['modelId']==names[d]
                assert np.allclose(node['translation'],[x,.862 if u==17699 else 0,-y+shift],atol=1e-6,rtol=0),(u,node['translation'])
                image=Image.alpha_composite(art.frame(src,base,d),art.frame(src,screen,d))
                check(node,trace,image,ref,d,yaw if ref==WALL else 0)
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
                if u in supports:
                    assert gaps[supports[u]]==(.002 if ref==TV else 0),(u,gaps)
                else:
                    assert ref==TV and abs(body[:,0,1].min())<1e-6
                checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,
                                  missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==24 and [r|{'mode':'whole'} for r in checks[:12]]==checks[12:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-televisions-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
