"""Compare kitchen equipment frames with their source and measure worktop bearings."""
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
from verify_architecture_ship_computers import area


def main(out,props):
    family='bar_props' if props else 'bar'
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/f'colony_architecture_hunter_{family}.yml')
            for m in group if m['type']=='cmu3DModel'}
    inventory='architecture-hunter-bar-props.json' if props else 'architecture-hunter-appliances.json'
    rows=json.loads((GENERATED/inventory).read_bytes())['placements']
    rows=[r for r in rows if r['prototype'] in {m['referencePrototype'] for m in models.values()}]
    art=Sources()
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        delays=m['spriteStates'][state]['delays']
        direction=m['referenceDirection']
        scale={'juicer1':.57,'processor':1,'glass_empty':.46,'vial':.52}.get(state,.69 if direction else .61)
        for i,dt in enumerate(delays):
            opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
            nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,**opts)
            stock=art.frame(m['referenceRsi'],state,direction,i)
            bottom=stock.getbbox()[3]
            pixels=np.array(stock)
            y,x=np.where(pixels[:,:,3]>0)
            rays=np.c_[(x-15.5)/32,(bottom-.5-y)/32]*[.74 if state=="processor" else scale,scale]
            _,paint=trace(nodes[None],rays,front=True,highest=True)
            assert np.array_equal(paint,pixels[y,x]),(model,i)
            frames.append(dict(model=model,frame=i,pixels=len(x)))
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in rows:
                if r['path']!=path:
                    continue
                u=r['uid']
                node=nodes[u]
                model=models[node['extras']['modelId']]
                x,y,yaw=r['world']
                dx,dy=map(float,model['groundOffset'].split(','))
                surface=model['placement']=='surface'
                assert np.allclose(node['translation'],[x+dx,.862 if surface else 0,-y-dy],atol=1e-6,rtol=0),(u,node['translation'])
                body=solids[u]
                contacts={}
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(u,k)
                    gap=-span.min(axis=2).max()
                    if gap<.1:
                        gaps[k]=round(float(gap),6)
                    bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-b[None,:,1,1])<=.002001)
                    if bearing.any():
                        contacts[k]=round(area(body,b,bearing),5)
                assert not surface or contacts,u
                checks.append(dict(path=path,uid=u,mode=mode,contacts=contacts,gaps=gaps,
                                   missing=[n for n in r['neighbors'] if n['uid'] not in solids]))
    assert len(checks)==(100 if props else 28)
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    name='bar-props' if props else 'bar'
    (GENERATED/f'architecture-hunter-{name}-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--props',action='store_true')
    args=parser.parse_args()
    main(args.out,args.props)
