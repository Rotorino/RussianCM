"""Replay terminal glass, original layers and actual table or wall contacts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_console_variants import frame
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from verify_architecture_ship_computers import area


def main(out,tech,watch,lexington):
    batch='lexington' if lexington else 'techweb' if tech else 'watch' if watch else 'records'
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/f'colony_architecture_ship_{batch}.yml')
            for m in group if m['type']=='cmu3DModel'}
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        _,delays=frame(state,m['referenceDirection'],0)
        assert m['spriteStates'][state]['delays']==delays
        for i,dt in enumerate(delays):
            opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:i])+dt/2)
            nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,**opts)
            stock=np.array(frame(state,0,i)[0])
            if lexington:
                y,x=np.mgrid[6:13,10:22].reshape(2,-1)
                scale,bottom=(.46,.72) if 'Pilot' in model else (.40,.70)
                rays=np.c_[(x-15.5)/32,(22.5-y)/32]*scale+[0,bottom]
            elif tech:
                y,x=np.where(stock[:,:,3]>0)
                rays=np.c_[(x-15.5)/32,(31.5-y)/32+(.035 if model.endswith('Grate') else 0)]
            elif watch:
                if state=='overwatch':
                    y,x=np.mgrid[12:19,9:23].reshape(2,-1)
                    rays=np.c_[(x-15.5)/32,(28.5-y)/32]
                    if model.endswith(('East','West')):
                        rays=rays*.46+[0,.01]
                else:
                    y,x=np.mgrid[6:13,10:22].reshape(2,-1)
                    rays=np.c_[(x-15.5)/32,(22.5-y)/32]
                    if model.endswith('Wall'):
                        rays[:,1]+=.862
            elif state=='terminal':
                y,x=np.mgrid[6:13,10:22].reshape(2,-1)
                rays=np.c_[(x-15.5)/32,(22.5-y)/32]*.70+[0,.066]
            else:
                y,x=np.mgrid[7:13,8:22].reshape(2,-1)
                rays=np.c_[(x-15.5)/32,(22.5-y)/32+.003]
            depth,paint=trace(nodes[None],rays,front=True,highest=True)
            assert np.array_equal(paint,stock[y,x]),(model,i,np.any(paint!=stock[y,x],axis=1).sum())
            frames.append(dict(model=model,frame=i,displayPixels=len(x)))
    rows=json.loads((GENERATED/'architecture-ship-computers.json').read_bytes())['placements']
    targets={ref for m in models.values() for ref in [m['referencePrototype'],*m.get('sourcePrototypes',[])]}
    rows=[r for r in rows if r['prototype'] in targets]
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            if lexington:
                # Whole-scene primitives merge rounded seat rails with separate blocks.
                # Reuse the regional part boundaries only after proving triangle parity.
                triangles=bounds(f.read_bytes(),triangles=True)
                if mode=='region':
                    original=triangles
                    regional=solids
                else:
                    assert original.keys()==triangles.keys()
                    for uid,faces in triangles.items():
                        assert original[uid].shape==faces.shape
                        available=np.ones(len(faces),dtype=bool)
                        for face in original[uid]:
                            error=np.abs(faces-face).max(axis=(1,2))
                            error[~available]=np.inf
                            index=error.argmin()
                            assert error[index]<1e-6,(uid,error[index])
                            available[index]=False
                    solids=regional
            for r in (r for r in rows if r['path']==path):
                u=r['uid']
                root=nodes[u]
                x,y,yaw=r['world']
                model=root['extras']['modelId']
                assert model in models
                floor=lexington or tech or (watch and u in (6056,6320,26594))
                if watch and 25203<=u<=25207:
                    assert abs(np.cos((root['extras']['renderYaw']-yaw)/2))<1e-6
                assert np.allclose(root['translation'],[x,0 if floor else .862,-y],atol=1e-6,rtol=0)
                assert abs(np.sin((root['extras']['sourceYaw']-yaw)/2))<1e-6
                body=solids[u]
                contacts={}
                gaps={}
                for k,other in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],other[None,:,1])-np.maximum(body[:,None,0],other[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(u,k,nodes[k]['extras']['modelId'])
                    gap=-span.min(axis=2).max()
                    if gap<.1:
                        gaps[k]=round(float(gap),6)
                    bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-other[None,:,1,1])<=.002001)
                    if bearing.any():
                        contacts[k]=area(body,other,bearing)
                if lexington:
                    peer=77 if u==3 else 96
                    assert not any(n['uid'] not in solids for n in r['neighbors'])
                    assert abs(gaps[peer])<1e-6
                    assert abs(body[:,0,1].min()-(.72 if u==3 else .70))<1e-6
                    other=solids[peer]
                    touch=np.abs(body[:,None,0,2]-other[None,:,1,2])<1e-6
                    span=np.minimum(body[:,None,1,:2],other[None,:,1,:2])-np.maximum(body[:,None,0,:2],other[None,:,0,:2])
                    contacts[peer]=round(float(np.maximum(span[touch],0).prod(axis=1).max()),6)
                    assert contacts[peer]>0
                elif model.endswith('AIWall'):
                    assert gaps.get(13909)==0
                elif model.endswith('Wall'):
                    assert gaps.get(10291)==0 and abs(body[:,0,1].min()-.862)<1e-6
                elif not floor or model.endswith('Grate'):
                    assert contacts,(u,model)
                if u==43976:
                    assert 43977 in gaps and gaps[43977]>0
                checks.append(dict(path=path,uid=u,mode=mode,model=model,contacts=contacts,clearances=gaps,
                                   bottom=round(float(body[:,0,1].min()),6),
                                   missing=[n for n in r['neighbors'] if n['uid'] not in solids]))
    assert len(checks)==(4 if lexington else 12 if tech else 20 if watch else 14)
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/f'architecture-ship-{batch}-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--tech',action='store_true')
    parser.add_argument('--watch',action='store_true')
    parser.add_argument('--lexington',action='store_true')
    args=parser.parse_args()
    main(args.out,args.tech,args.watch,args.lexington)
