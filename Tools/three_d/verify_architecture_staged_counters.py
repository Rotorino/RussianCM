"""Compare source pixels, support and solid intervals in each private GLB."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from architecture_staged_batch import DRAFTS
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def verify(family):
    radio=family=='mohawk_radio'
    assert radio or family=='ship_coffee'
    name=family.replace('_','-')
    out=Path(os.environ['TEMP'])/('cmu-architecture-'+name)
    doc=json.loads((GENERATED/('architecture-ship-mounted.json' if radio else 'architecture-ship-coffee.json')).read_bytes())
    model,=[m for _,group in bm.model_files(DRAFTS/f'colony_architecture_{family}.yml') for m in group if m['type']=='cmu3DModel']
    art=Sources()
    def check(node,trace,state,side=False):
        pixels=np.array(art.frame(model['referenceRsi'],state,0))
        y,x=np.where(pixels[:,:,3]>0)
        if radio:
            xy=np.c_[(x-15.5)/32,1.55+(15.5-y)/32]
        else:
            xy=np.c_[(x-15.5)/36,(23.5-y)/32]
        _,colors=trace(node,xy,front=not side,side=side,highest=True)
        assert np.array_equal(pixels[y,x],colors),(state,side,np.any(pixels[y,x]!=colors,axis=1).sum())
        return len(x)
    frames={}
    for state in model['spriteStates']:
        nodes,trace=placed_meshes(out/(model['id']+'.glb'),standalone=True,scene_name=state)
        frames[state]=check(nodes[None],trace,state)
    rows=[a for a in doc['placements'] if a['prototype'] in model['sourcePrototypes']]
    assert len(rows)==(8 if radio else 32)
    records=[]
    for path in sorted({r['path'] for r in rows}):
        assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==doc['sources'][path]
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for row in [r for r in rows if r['path']==path]:
                u=row['uid']
                node=nodes[u]
                assert node['extras']['modelId']==model['id']
                x,y,_=row['world']
                assert np.allclose(np.array(node['translation'])[[0,2]],[x,-y],atol=1e-5,rtol=0)
                check(node,trace,model['referenceState'],radio)
                body=solids[u]
                gaps={}
                contact=[]
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=float(-span.min(axis=2).max())
                    assert gap>=-1e-6,(path,u,k,gap)
                    gaps[k]=round(gap,6)
                    if radio:
                        if k in (31,48) and abs(gap)<1e-6 and np.any((span[:,:,1:]>1e-4).all(axis=2)&(span[:,:,0]>-1e-6)):
                            contact.append(k)
                    elif abs(gap-.002)<1e-6 and np.any((span[:,:,[0,2]]>1e-4).all(axis=2)&
                            (np.abs(body[:,None,0,1]-b[None,:,1,1]-.002)<1e-6)):
                        contact.append(k)
                assert contact,(path,u,gaps)
                if not radio and u==2392:
                    assert 2168 in contact and nodes[2389]['extras']['modelId']=='CMU3DShipMugRack'
                records.append(dict(path=path,mode=mode,uid=u,translation=node['translation'],contact=contact,gaps=gaps,
                     missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert [r|{'mode':'whole'} for r in records if r['mode']=='region']==[r for r in records if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    assert len(hashes)==(17 if radio else 23)
    (GENERATED/f'architecture-{name}-review.json').write_text(json.dumps(
        dict(frames=frames,placements=records,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    verify(sys.argv[1])
