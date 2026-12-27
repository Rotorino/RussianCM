"""Replay Hunter machinery from the saved powered layers and each original clock."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from author_architecture_hunter_appliances import RSI
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from verify_architecture_ship_computers import area


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_appliances.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        for state,pose in m['spriteStates'].items():
            delays=pose['delays']
            for i,dt in enumerate(delays):
                opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
                nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,**opts)
                image=art.frame(RSI,state,frame=i)
                if state.startswith('dinnerware-'):
                    image=Image.alpha_composite(art.frame(RSI,'dinnerware'),image)
                pixels=np.array(image)
                y,x=np.where(pixels[:,:,3]>0)
                width,step,lift=.90,.041,0
                if state.startswith('mw'):
                    width,step,lift=.64,.02,.012
                elif state.startswith('table2'):
                    step=.049
                elif state.startswith(('seeds','nutri')):
                    width=.78
                elif state.startswith(('dinnerware','mixer','dispenser')):
                    step=.048
                if model.endswith('RaisedDeck'):
                    lift=.05 if state=='grinder' else .054
                _,paint=trace(nodes[None],np.c_[(x-15.5)*width/32,(image.getbbox()[3]-.5-y)*step+lift],front=True,highest=True)
                assert np.array_equal(paint,pixels[y,x]),(model,state,i)
                frames.append(dict(model=model,state=state,frame=i,pixels=len(x)))
    rows=[r for r in json.loads((GENERATED/'architecture-hunter-appliances.json').read_bytes())['placements']
          if r['prototype'] in {m['referencePrototype'] for m in models.values()}]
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
                model=node['extras']['modelId']
                assert node['extras']['spriteStatePreview']['state']==models[model]['referenceState']
                dx,dy=map(float,models[model]['groundOffset'].split(','))
                x,y,_=r['world']
                height=.862 if 'Microwave' in model else 0
                assert np.allclose(node['translation'],[x+dx,height,-y-dy],rtol=0,atol=1e-6)
                body=solids[u]
                low=body[:,0,1].min()
                assert abs(low-{202002:.054,204400:.05}.get(u,height))<1e-6
                gaps={}
                contacts={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(u,k)
                    gap=-span.min(axis=2).max()
                    if gap<.1:
                        gaps[k]=round(float(gap),6)
                    bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-b[None,:,1,1])<=.002002)
                    if bearing.any():
                        contacts[k]=round(area(body,b,bearing),5)
                assert low<1e-6 or contacts,u
                checks.append(dict(path=path,uid=u,model=model,mode=mode,gaps=gaps,contacts=contacts,bottom=round(float(low),6),
                                   missing=[n for n in r['neighbors'] if n['uid'] not in solids]))
    assert len(checks)==30
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-appliance-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
