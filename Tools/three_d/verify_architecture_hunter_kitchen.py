"""Measure each independent portion and rack against the floor or its actual grate."""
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


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_kitchen.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,scene_name=state)
        pixels=np.array(art.frame(m['referenceRsi'],state))
        y,x=np.where(pixels[:,:,3]>0)
        lift=.05 if model.endswith('RaisedDeck') else 0
        if state=='spike':
            _,paint=trace(nodes[None],np.c_[(x-15.5)/32,(30.5-y)*.067+lift],highest=True,front=True)
        else:
            _,paint=trace(nodes[None],np.c_[(x-15.5)/80,(y-15.5)/80],highest=True)
        assert np.array_equal(paint,pixels[y,x]),model
        frames.append(dict(model=model,pixels=len(x)))
    checks=[]
    rows=json.loads((GENERATED/'architecture-hunter-spikes.json').read_bytes())['placements']
    owners={r['uid']:r for r in rows}
    for r in rows:
        for v in r['neighbors']:
            if v['delta']==[0,0] and v['prototype'].startswith('CMUHunterShipPlacedFoodMeat'):
                owners[v['uid']]=r
    assert len(owners)==21
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for u,r in owners.items():
                if r['path']!=path:
                    continue
                grate=next((v['uid'] for v in r['neighbors'] if v['delta']==[0,0] and 'HunterGrate' in v['prototype']),None)
                model=nodes[u]['extras']['modelId']
                assert model in models and model.endswith('RaisedDeck')==bool(grate)
                offset=map(float,models[model]['groundOffset'].split(','))
                dx,dy=offset
                assert np.allclose(nodes[u]['translation'],[r['world'][0]+dx,0,-r['world'][1]-dy],atol=1e-6,rtol=0)
                body=solids[u]
                bottom=round(float(body[:,0,1].min()),6)
                assert bottom==(.05 if grate else 0)
                contacts={}
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=-span.min(axis=2).max()
                    assert gap>=-1e-6,(u,k,gap)
                    if gap<=.1:
                        gaps[k]=round(float(gap),6)
                    bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-b[None,:,1,1])<=1e-6)
                    if bearing.any():
                        contacts[k]=area(body,b,bearing)
                if grate:
                    assert contacts.get(grate,0)>0
                checks.append(dict(path=path,uid=u,mode=mode,gaps=gaps,grate=grate,contacts=contacts,bottom=bottom,
                                   missing=[v for v in r['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==42
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-kitchen-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
