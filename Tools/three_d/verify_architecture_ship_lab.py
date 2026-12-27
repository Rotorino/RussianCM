"""Check two bench scanners, two dispensers and the industrial cabinet."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_lab import MACHINES,SCAN,DISP,RESEARCH,FOLDER
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from verify_architecture_ship_mixers import check


def scanner(node,trace,image):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    _,paint=trace(node,np.c_[(x-15.5)/32,(26.5-y)/32],front=True,highest=True)
    assert np.array_equal(paint,stock[y,x])
    return dict(samples=len(y),lit=0)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-lab'
    survey=json.loads((GENERATED/'architecture-ship-lab.json').read_bytes())
    selected=[r for r in survey['placements'] if r['prototype'] in (*MACHINES,RESEARCH)]
    art=Sources()
    frames={}
    saved={}
    for ref,(name,file,base,screen) in MACHINES.items():
        src=FOLDER+file+'.rsi'
        shell=art.frame(src,base)
        for entry in art.metadata[src]['states']:
            state=entry['name']
            if screen and state not in (base,screen):
                continue
            delays=entry.get('delays',[[1]])[0]
            for i,dt in enumerate(delays):
                opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                image=art.frame(src,state,0,i)
                if ref==SCAN:
                    sample=(scanner,image)
                elif state==screen:
                    sample=(check,Image.alpha_composite(shell,image),image)
                else:
                    sample=(check,shell,Image.new('RGBA',shell.size))
                frames[f'{name}/{state}/{i}']=sample[0](nodes[None],trace,*sample[1:])
                if state==(screen or base):
                    saved[name]=sample
    assert len(frames)==21
    checks=[]
    for mode in ('region','whole'):
        for path in sorted({r['path'] for r in selected}):
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            for row in selected:
                if row['path']!=path:
                    continue
                u=row['uid']
                ref=row['prototype']
                name=MACHINES[DISP if ref==RESEARCH else ref][0]
                x,y,yaw=row['world']
                node=nodes[u]
                assert node['extras']['modelId']==name
                assert np.allclose(node['translation'],[x,.837 if ref==SCAN else 0,-y]),node['translation']
                sample=saved[name]
                sample[0](node,trace,*sample[1:])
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
                if ref==SCAN:
                    assert gaps[{885:3286,3247:289}[u]]==.001
                else:
                    assert abs(body[:,0,1].min())<1e-6
                checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,
                    missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==10 and [r|{'mode':'whole'} for r in checks[:5]]==checks[5:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-lab-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
