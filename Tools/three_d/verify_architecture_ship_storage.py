"""Validate the stock offset, direction colors and complete coincident cabinet group."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_storage import IDS,REF,SRC
from author_redux_coverage import Sources
from ship_storage_placement import CABINETS,SPRITE,group_cases
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    _,paint=trace(node,np.c_[(x-31.5)/32,(31.5-y)/24],front=True,highest=True)
    assert np.array_equal(paint,stock[y,x])
    return len(y)


def check_group_guards():
    rows=[dict(id=i,prototype=p,position=[0,0,0],yaw=0,modelId=m,matchKind='exact')
          for i,(p,m) in enumerate(CABINETS.items(),1)]
    defaults={p:dict(Sprite=SPRITE) for p in CABINETS}
    records={e['id']:dict(components=dict(Transform=dict(parent=10,pos='0,0'))) for e in rows}
    for change in ('none','missing','duplicate','shift','rotate','sprite','grid','fallback'):
        sample=deepcopy(rows)
        saved=deepcopy(records)
        if change=='missing':
            sample.pop()
        if change=='duplicate':
            sample.append(sample[-1].copy())
        if change=='shift':
            sample[-1]['position'][0]=.01
        if change=='rotate':
            sample[-1]['yaw']=1.57
        if change=='sprite':
            saved[6]['components']['Sprite']={'visible':False}
        if change=='grid':
            saved[6]['components']['Transform']['parent']=2
        if change=='fallback':
            sample[-1]['matchKind']='inherited'
        group_cases(sample,saved,defaults)
        assert sum('sharedCabinet' in e for e in sample)==(5 if change=='none' else 0),change


def main():
    check_group_guards()
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-storage'
    original=out.parent/'cmu-architecture-storage-before'
    survey=json.loads((GENERATED/'architecture-ship-lab.json').read_bytes())
    art=Sources()
    frames={}
    for d,name in enumerate(IDS):
        nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True)
        frames[name]=check(nodes[None],trace,art.frame(SRC,'chemstorage',d))
    checks=[]
    for mode in ('region','whole'):
        for row in survey['placements']:
            if row['prototype']!=REF:
                continue
            path=row['path']
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            u=row['uid']
            node=nodes[u]
            x,y,yaw=row['world']
            assert node['extras']['modelId']==IDS[0] and np.allclose(node['translation'],[x+.5,0,-y])
            check(node,trace,art.frame(SRC,'chemstorage'))
            body=solids[u]
            assert abs(body[:,0,1].min())<1e-6
            gaps={}
            shared={}
            if u==458:
                owners=[400,458,464,499,4907,4908]
                assert node['extras']['cabinetOwners']==owners
                assert {nodes[k]['extras']['sourcePrototype'] for k in owners}==set(CABINETS)
                old=bounds((original/p.name).read_bytes())
                for k in set(owners)-{u}:
                    assert nodes[k]['extras']['sharedCabinet']==u and k not in solids
                    b=old[k]
                    span=np.minimum(old[u][:,None,1],b[None,:,1])-np.maximum(old[u][:,None,0],b[None,:,0])
                    shared[k]=round(float(span.min(axis=2).max()),6)
                    assert shared[k]>.25
            else:
                assert 'cabinetOwners' not in node['extras']
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                if round(gap,6)<1:
                    gaps[k]=round(gap,6)
            checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,priorOverlaps=shared,
                missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    # The original fallback cabinets differ between export paths. Compare repaired geometry.
    assert len(checks)==8
    for regional, whole in zip(checks,checks[4:]):
        assert regional | {'mode':'whole','priorOverlaps':whole['priorOverlaps']} == whole
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-storage-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
