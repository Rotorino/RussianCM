"""All source clock frames and both placed controls in the Bush cabin."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_bush_controls import BUTTON,TOWER
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image,button,reverse=False):
    stock=np.array(image)
    y,x=np.where(stock[:,:,3]>0)
    z=1.335+(15.5-y)/32 if button else (31.5-y)/18
    _,paint=trace(node,np.c_[(-1 if reverse else 1)*(x-15.5)/32,z],front=True,highest=not reverse,lowest=reverse)
    assert np.array_equal(paint,stock[y,x]),(button,reverse,np.any(paint!=stock[y,x],axis=1).sum())
    return len(y)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-bush-controls'
    targets={676:('CMU3DBushKitchenSwitch',BUTTON,'doorctrl'),743:('CMU3DBushMappingTower',TOWER,'blackmapping_comp')}
    art=Sources()
    frames={}
    for uid,(name,src,pose) in targets.items():
        art.frame(src,pose)
        for entry in art.metadata[src]['states']:
            state=entry['name']
            if uid==743 and state!=pose:
                continue
            delays=entry.get('delays',[[1]])[0]
            for i,dt in enumerate(delays):
                opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                frames[f'{state}/{i}']=check(nodes[None],trace,art.frame(src,state,0,i),uid==676)
    assert len(frames)==17
    rows=json.loads((GENERATED/'architecture-ship-bush-systems.json').read_bytes())['placements']
    checks=[]
    for mode in ('region','whole'):
        p=out/f'USSBushMultiZ0-{mode}.glb'
        nodes,trace=placed_meshes(p)
        solids=bounds(p.read_bytes())
        for row in rows:
            u=row['uid']
            if u not in targets:
                continue
            name,src,pose=targets[u]
            node=nodes[u]
            x,y,_=row['world']
            assert node['extras']['modelId']==name and np.allclose(node['translation'],[x,0,-y])
            check(node,trace,art.frame(src,pose),u==676,u==676)
            body=solids[u]
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                gaps[k]=round(gap,6)
            if u==676:
                assert gaps[1284]==0
            else:
                assert abs(body[:,0,1].min())<1e-6 and gaps[4571]>0
            checks.append(dict(path=row['path'],mode=mode,uid=u,gaps=gaps,
                               missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==4 and [r|{'mode':'whole'} for r in checks[:2]]==checks[2:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-bush-controls-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
