"""Verify guide and deck heights, source animation and every open tile in each export."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_elevators import NAME,SRC,LOW,HIGH,UP,DOWN
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
import build_models as bm


def check(node,trace,stock):
    y,x=np.indices((160,160)).reshape(2,-1)
    z,rgba=trace(node,np.c_[(x-79.5)/32,(y-79.5)/32],highest=True)
    assert np.array_equal(rgba,np.asarray(stock)[y,x])
    inside=(x>=4)&(x<156)&(y>=4)&(y<156)
    assert np.allclose(z[~inside],0,atol=1e-6)
    assert np.ptp(z[inside])<1e-6
    return round(float(z[inside][0]),6)


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-elevators'
    doc=json.loads((GENERATED/'architecture-ship-elevators.json').read_bytes())
    art=Sources()
    stock=art.frame(SRC,LOW)
    frames={}
    for state in (LOW,HIGH,UP,DOWN):
        delays=next(e for e in art.metadata[SRC]['states'] if e['name']==state).get('delays',[[1]])[0]
        samples=[]
        for i,dt in enumerate(delays):
            opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
            nodes,trace=placed_meshes(out/(NAME+'.glb'),standalone=True,**opts)
            samples.append(check(nodes[None],trace,art.frame(SRC,state,0,i)))
        frames[state]=samples
    assert frames[LOW]==[-.92] and frames[HIGH]==[0]
    assert len(frames[UP])==21 and frames[UP]==frames[DOWN][::-1]
    assert np.allclose(np.diff(frames[LOW]+frames[UP]),.92/21,atol=1.1e-6)
    checks=[]
    for mode in ('region','whole'):
        for row in doc['placements']:
            path=row['path']
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==doc['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            raw=p.read_bytes()
            size,=struct.unpack_from('<I',raw,12)
            roots=json.loads(raw[20:20+size])['nodes']
            nodes,trace=placed_meshes(p)
            u=row['uid']
            node=nodes[u]
            x,y,yaw=row['world']
            assert yaw==0 and node['extras']['modelId']==NAME
            assert np.allclose(node['translation'],[x,0,-y])
            assert check(node,trace,stock)==-.92
            cuts=[]
            surround=[]
            for n in roots:
                if not n.get('name','').startswith('Tile '):
                    continue
                a,z,b=n['translation']
                dx,dy=a+.5-x,.5-b-y
                if max(abs(dx),abs(dy))<=2:
                    assert n.get('extras',{}).get('openingSources')==[{'id':u,'kind':'floorOpening'}]
                    assert n['extras']['floorFragments']==[] and 'mesh' not in n and not n.get('children')
                    cuts.append((dx,dy))
                elif max(abs(dx),abs(dy))==3:
                    assert 'mesh' in n or n.get('children')
                    surround.append((dx,dy))
            assert len(cuts)==25 and len(set(cuts))==25 and surround
            solids=bounds(raw)
            body=solids[u]
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                if round(gap,6)<1:
                    gaps[k]=round(gap,6)
            checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,cuts=sorted(cuts),rim=sorted(surround),
                               missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==14 and [r|{'mode':'whole'} for r in checks[:7]]==checks[7:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-elevators-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
