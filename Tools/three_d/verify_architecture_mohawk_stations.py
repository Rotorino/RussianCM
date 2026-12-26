"""Replay the cabin console faces, independent artwork layers and nearby seats."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def project(node,trace,state,mask):
    y,x=np.where(mask)
    front=state=='gunnery'
    west=state.startswith('overwatch')
    bottom=84 if front else 87 if west else 92
    horizontal=(x-31.5)/32
    height=(bottom-y-.5)*(.03125 if front else .027 if west else .0215)
    return trace(node,np.c_[horizontal if front else -horizontal,height],
                 front=front,side=not front,highest=not west,lowest=west)


def verify_single(model,art,file):
    state=model['referenceState']
    delays=model['spriteStates'][state]['delays']
    for i,dt in enumerate(delays):
        opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
        nodes,trace=placed_meshes(file,standalone=True,**opts)
        ref=np.array(art.frame(model['referenceRsi'],state,0,i))
        mask=ref[:,:,3]>0
        _,paint=project(nodes[None],trace,state,mask)
        assert np.array_equal(paint,ref[mask]),(model['id'],i,np.count_nonzero(np.any(paint!=ref[mask],axis=1)))
        yield dict(model=model['id'],frame=i,pixels=len(paint))


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_stations.yml')
            for m in group if m['type']=='cmu3DModel'}
    refs={ref:m for m in models.values() for ref in m['sourcePrototypes']}
    art=Sources()
    frames=[item for name,m in models.items() for item in verify_single(m,art,out/(name+'.glb'))]
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    rows=[r for r in rows if r['prototype'] in refs]
    assert len(rows)==28
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        group=[r for r in rows if r['path']==path]
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in group:
                u=r['uid']
                n=nodes[u]
                m=refs[r['prototype']]
                state=m['referenceState']
                assert n['extras']['modelId']==m['id']
                dx,dy=map(float,m['groundOffset'].split(','))
                x,y,yaw=r['world']
                assert yaw==0 and np.allclose(n['translation'],[x+dx,0,-y-dy],rtol=0,atol=1e-6)
                body=solids[u]
                assert abs(body[:,0,1].min())<1e-6
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=-span.min(axis=2).max()
                    assert gap>=-1e-6,(path,u,k,gap)
                    gaps[k]=round(float(gap),6)
                if u in (135,247):
                    for chair in ((137,) if u==135 else (245,248)):
                        assert 'Seat' in nodes[chair]['extras']['modelId'] and 0<gaps[chair]<1
                if u in (72,73):
                    assert gaps[41]==gaps[43]==0 and gaps[70]>0 and gaps[71]>0
                image=art.frame(m['referenceRsi'],state)
                joint=None
                if state in ('armory_module-full','overwatch_module'):
                    partner,=[v for v in group if v['world']==r['world'] and v['uid']!=u]
                    joint=partner['uid']
                    assert gaps[joint]==0 and nodes[joint]['translation']==n['translation']
                    base=refs[partner['prototype']]
                    backing=art.frame(base['referenceRsi'],base['referenceState'])
                    stock=np.array(Image.alpha_composite(backing,image))
                    mask=stock[:,:,3]>0
                    depth,paint=project(n,trace,state,mask)
                    rear,under=project(nodes[joint],trace,state,mask)
                    shared=np.isfinite(depth)&np.isfinite(rear)
                    assert shared.any()
                    assert ((depth[shared]<rear[shared]) if state.startswith('overwatch') else
                            (depth[shared]>rear[shared])).all()
                    paint[~np.isfinite(depth)]=under[~np.isfinite(depth)]
                else:
                    stock=np.array(image)
                    mask=stock[:,:,3]>0
                    _,paint=project(n,trace,state,mask)
                assert np.array_equal(paint,stock[mask]),(path,u)
                checks.append(dict(path=path,uid=u,model=m['id'],mode=mode,gaps=gaps,backing=joint,pixels=len(paint),
                                   missing=[v for v in r['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==56 and sum(r['backing'] is not None for r in checks)==24
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-mohawk-stations-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
