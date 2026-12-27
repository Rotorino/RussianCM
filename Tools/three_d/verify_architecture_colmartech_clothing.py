"""Replay clothing vendor fronts and test the exported clearances at each saved bay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_colmartech_clothing import RSI,POLICE
from author_architecture_colmartech_gear import SHELVES
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
import scene


def bounds(raw, *, triangles=False):
    length,=struct.unpack_from('<I',raw,12)
    doc=json.loads(raw[20:20+length])
    buf=memoryview(raw)[28+length:]

    def boxes(node,parent):
        x,y,z,w=node.get('rotation',[0,0,0,1])
        mat=np.array([[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),0],
                      [2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),0],
                      [2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y),0],[0,0,0,1.]])
        mat[:3,:3]*=node.get('scale',[1,1,1])
        mat[:3,3]=node.get('translation',[0,0,0])
        mat=parent@mat
        for child in node.get('children',[]):
            yield from boxes(doc['nodes'][child],mat)
        if 'mesh' not in node:
            return
        for prim in doc['meshes'][node['mesh']]['primitives']:
            a=doc['accessors'][prim['attributes']['POSITION']]
            view=doc['bufferViews'][a['bufferView']]
            assert a['componentType']==5126 and not view.get('byteStride')
            p=np.frombuffer(buf,dtype='<f4',count=3*a['count'],offset=view.get('byteOffset',0)+a.get('byteOffset',0))
            world=p.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
            if triangles:
                indices=doc['accessors'][prim['indices']]
                iv=doc['bufferViews'][indices['bufferView']]
                dtype={5121:'u1',5123:'<u2',5125:'<u4'}[indices['componentType']]
                ids=np.frombuffer(buf,dtype=dtype,count=indices['count'],
                                  offset=iv.get('byteOffset',0)+indices.get('byteOffset',0))
                yield world[ids].reshape(-1,3,3)
                continue
            grouped=world.reshape(-1,24,3) if len(world)%24==0 else world[None]
            yield np.stack((grouped.min(axis=1),grouped.max(axis=1)),axis=1)

    return {n['extras']['savedUid']:np.concatenate(list(boxes(n,np.eye(4))))
            for n in doc['nodes'] if 'savedUid' in n.get('extras',{}) and ('mesh' in n or n.get('children'))}


def check_print(art,root,trace,width,state,rsi):
    stock=np.asarray(Image.alpha_composite(art.frame(rsi,'off'),art.frame(rsi,state)))
    y,x=np.indices((32,32))
    rays=np.c_[(x.ravel()-15.5)*width/32,(31.5-y.ravel())/19]
    depth,paint=trace(root,rays,front=True,highest=True)
    assert np.array_equal(paint.reshape(stock.shape),stock),(state,int(np.any(paint.reshape(stock.shape)!=stock,axis=2).sum()))
    assert np.all(np.isfinite(depth))
    return len(rays)


def main(out,gear):
    art=Sources()
    rows=json.loads((GENERATED/'architecture-colmartech-inventory.json').read_bytes())['placements']
    cabinets={s.title().replace('_',''):RSI.replace('clothing.rsi',s+'.rsi') for s in SHELVES} if gear else {'Clothing':RSI,'Police':RSI}
    rows=[r for r in rows if r['sprite'] in cabinets.values()]
    states=[]
    for suffix,rsi in cabinets.items():
        width=.75 if suffix=='Police' else 1
        for state in ('base','off'):
            nodes,trace=placed_meshes(out/f'CMU3DShipColMarTech{suffix}.glb',standalone=True,scene_name=state)
            states.append(dict(suffix=suffix,state=state,samples=check_print(art,nodes[None],trace,width,state,rsi)))
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for row in (r for r in rows if r['path']==path):
                u=row['uid']
                root=nodes[u]
                police=row['prototype']==POLICE
                suffix=next(k for k,v in cabinets.items() if v==row['sprite']) if gear else 'Police' if police else 'Clothing'
                assert root['extras']['modelId']=='CMU3DShipColMarTech'+suffix
                x,y,yaw=row['world']
                assert abs(yaw)<1e-6 and np.allclose(root['translation'],[x,0,-y],atol=1e-6,rtol=0)
                body=solids[u]
                assert abs(body[:,0,1].min())<1e-6
                samples=check_print(art,root,trace,.75 if police else 1,'base',row['sprite'])
                gaps={}
                missing=[]
                overlaps={}
                for peer in row['neighbors']:
                    k=peer['uid']
                    if k not in solids:
                        missing.append(k)
                        continue
                    other=solids[k]
                    span=np.minimum(body[:,None,1],other[None,:,1])-np.maximum(body[:,None,0],other[None,:,0])
                    if (span>1e-6).all(axis=2).any():
                        overlaps[k]=peer['prototype']
                    if peer['delta']==[0,0]:
                        gaps[k]=round(float(-span.min(axis=2).max()),6)
                checks.append(dict(path=path,uid=u,mode=mode,samples=samples,clearances=gaps,
                                   missing=missing,overlaps=overlaps))
    assert len(checks)==(140 if gear else 170)
    if not gear:
        windows=[g for r in checks if 17613<=r['uid']<=17617 for g in r['clearances'].values()]
        assert windows==[.005]*20
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/('architecture-colmartech-gear-review.json' if gear else 'architecture-colmartech-clothing-review.json')).write_text(
        json.dumps(dict(placements=checks,states=states,exports=hashes),indent=2)+'\n',encoding='utf-8')
    assert not any(r['overlaps'] for r in checks)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--gear',action='store_true')
    args=parser.parse_args()
    main(args.out,args.gear)
