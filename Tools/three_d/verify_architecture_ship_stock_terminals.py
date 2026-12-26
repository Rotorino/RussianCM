"""Check stock terminal display cycles and backing in the two real wall locations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_stock_terminals import PREFIX,INTEL,STOCK
from author_console_variants import frame
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from verify_architecture_ship_computers import area


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_ship_stock_terminals.yml')
            for m in group}
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        _,delays=frame(state,m['referenceDirection'],0)
        assert m['spriteStates'][state]['delays']==delays
        for i,dt in enumerate(delays):
            nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,animation=state,seconds=sum(delays[:i])+dt/2)
            stock=np.array(frame(state,0,i)[0])
            y,x=np.mgrid[6:13,10:22].reshape(2,-1)
            rays=np.c_[(x-15.5)/32,(22.5-y)/32]
            if model.endswith('Wall'):
                rays[:,1]+=.862
            elif m['referencePrototype']==STOCK:
                rays=rays*.46+[0,.01]
            depth,paint=trace(nodes[None],rays,front=True,highest=True)
            assert np.array_equal(paint,stock[y,x]),(model,i)
            frames.append(dict(model=model,frame=i,displayPixels=len(x)))
    rows=json.loads((GENERATED/'architecture-ship-computers.json').read_bytes())['placements']
    rows=[r for r in rows if r['prototype'] in (INTEL,STOCK)]
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in (r for r in rows if r['path']==path):
                u=r['uid']
                root=nodes[u]
                x,y,yaw=r['world']
                model=root['extras']['modelId']
                assert model in models and model.startswith(PREFIX)
                assert np.allclose(np.array(root['translation'])[[0,2]],[x,-y],atol=1e-6,rtol=0)
                assert abs(np.sin((root['extras']['sourceYaw']-yaw)/2))<1e-6
                body=solids[u]
                contacts={}
                overlaps={}
                for k,other in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],other[None,:,1])-np.maximum(body[:,None,0],other[None,:,0])
                    if (span>1e-6).all(axis=2).any():
                        overlaps[k]=nodes[k]['extras']['modelId']
                    if model.endswith('Wall'):
                        if nodes[k]['extras']['modelId']!='CMU3DMetalAlmayerStructuralWall':
                            continue
                        axis=0 if r['prototype']==INTEL else 2
                        projected=span[:,:,[dim for dim in range(3) if dim!=axis]]
                        hit=(projected>1e-6).all(axis=2)&(np.abs(span[:,:,axis])<1e-6)
                        if hit.any():
                            contacts[k]=round(float(np.prod(projected[hit],axis=1).max()),6)
                    else:
                        bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-other[None,:,1,1]-.002)<1e-6)
                        if bearing.any():
                            contacts[k]=area(body,other,bearing)
                checks.append(dict(path=path,uid=u,mode=mode,model=model,contacts=contacts,overlaps=overlaps,
                                   bottom=round(float(body[:,0,1].min()),6),
                                   missing=[n for n in r['neighbors'] if n['uid'] not in solids]))
    assert len(checks)==30 and len(frames)==192
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-stock-terminals-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')
    assert all(r['contacts'] and not r['overlaps'] for r in checks)
    assert {r['uid'] for r in checks if r['model'].endswith('Wall')}=={2917,45266}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
