"""Verify the stock paint, desk support, deck and wall contacts in both exports."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_furnishings import BASKET,PANEL,MONITOR
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image,src):
    stock=np.array(image)
    y,x=np.where(stock[:,:,3]>0)
    z=1.62+(15.5-y)/32 if src==MONITOR else (y-22)/20 if src==BASKET else (y-15.5)/32
    _,paint=trace(node,np.c_[(x-15.5)/32,z],front=src==MONITOR,highest=True)
    assert np.array_equal(paint,stock[y,x]),(src,np.any(paint!=stock[y,x],axis=1).sum())
    return len(y)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-furnishings'
    targets={'DogBed':('CMU3DShipBasket',BASKET,'dogbed'),
             'RMCKeycardDevice':('CMU3DShipDeskIndicator',PANEL,'auth_off'),
             'RMCTelescreen':('CMU3DShipTelescreen',MONITOR,'telescreen')}
    supports={77:41,21620:46275,49888:37119,6004:2067,6005:2069,24892:9307,24893:9309}
    art=Sources()
    frames={}
    for name,src,pose in targets.values():
        art.frame(src,pose)
        for entry in art.metadata[src]['states']:
            state=entry['name']
            if state!=pose and not (src==PANEL and state=='auth_on'):
                continue
            delays=entry.get('delays',[[1]])[0]
            for i,dt in enumerate(delays):
                opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,**opts)
                frames[f'{state}/{i}']=check(nodes[None],trace,art.frame(src,state,0,i),src)
    assert len(frames)==5
    rows=json.loads((GENERATED/'architecture-ship-displays.json').read_bytes())['placements']
    checks=[]
    for mode in ('region','whole'):
        for p in sorted(out.glob(f'*-{mode}.glb')):
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            for row in rows:
                u=row['uid']
                if row['prototype'] not in targets or Path(row['path']).stem!=p.stem.split('-')[0]:
                    continue
                name,src,pose=targets[row['prototype']]
                node=nodes[u]
                x,y,_=row['world']
                assert node['extras']['modelId']==name and np.allclose(node['translation'],[x,.862 if src==PANEL else 0,-y])
                check(node,trace,art.frame(src,pose),src)
                body=solids[u]
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=float(-span.min(axis=2).max())
                    assert gap>=-1e-6,(u,k,gap)
                    if gap<1:
                        gaps[k]=round(gap,6)
                if u in supports:
                    assert gaps[supports[u]]==(.002 if src==PANEL else 0)
                else:
                    assert src==BASKET and abs(body[:,0,1].min())<1e-6
                checks.append(dict(path=row['path'],mode=mode,uid=u,gaps=gaps,
                                  missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==20 and [r|{'mode':'whole'} for r in checks[:10]]==checks[10:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-furnishings-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
