"""Replay all bulb and tube states and verify eight exact cabin mount planes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from architecture_staged_batch import DRAFTS
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def main():
    folder=Path(os.environ['TEMP'])/'cmu-architecture-ship-red-lights'
    models={m['id']:m for _,group in bm.model_files(DRAFTS/'colony_architecture_ship_red_lights.yml') for m in group}
    states={}
    for name,model in models.items():
        width=.05 if name.endswith('Bulb') else .3
        for state in model['poweredLightStates']:
            nodes,trace=placed_meshes(folder/(name+'.glb'),standalone=True,scene_name=state)
            depths,_=trace(nodes[None],np.c_[np.linspace(-width,width,23),np.full(23,2.3)],front=True,highest=True)
            assert np.allclose(depths,.5,atol=1e-6), (state,depths)
            states[f'{name}/{state}']=len(depths)
    assert len(states)==10
    doc=json.loads((GENERATED/'architecture-ship-red-lights.json').read_bytes())
    checks=[]
    for path,digest in doc['sources'].items():
        assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==digest
        for mode in ('region','whole'):
            f=folder/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in doc['placements']:
                if r['path']!=path:
                    continue
                u=r['uid']
                model=nodes[u]['extras']['modelId']
                assert models[model]['sourcePrototypes']==[r['prototype']]
                x,y,yaw=r['world']
                assert np.allclose(nodes[u]['translation'],[x,0,-y])
                delta=[round(np.sin(yaw)),round(-np.cos(yaw))]
                wall,=[n['uid'] for n in r['neighbors'] if 'Wall' in n['prototype'] and n['delta']==delta]
                body=solids[u]
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=float(-span.min(axis=2).max())
                    assert gap>=-1e-6,(u,k,gap)
                    gaps[k]=round(gap,6)
                assert gaps[wall]==0,(u,wall,gaps)
                checks.append(dict(path=path,uid=u,mode=mode,model=model,wall=wall,gaps=gaps,
                                   missing=[n for n in r['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==16
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in folder.glob('*.glb')}
    (GENERATED/'architecture-ship-red-lights-review.json').write_text(json.dumps(
        dict(placements=checks,states=states,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
