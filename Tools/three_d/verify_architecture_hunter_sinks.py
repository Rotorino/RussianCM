"""Measure actual basin mounts against their own wall panels in both placed exports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from verify_architecture_ship_computers import area


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_sinks.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        f=out/(model+'.glb')
        east=model.endswith('East')
        delays=m['spriteStates'][state]['delays']
        assert len(delays)==9
        for i,dt in enumerate(delays):
            nodes,trace=placed_meshes(f,standalone=True,animation=state,seconds=sum(delays[:i])+dt/2)
            pixels=np.array(art.frame(m['referenceRsi'],state,m['referenceDirection'],i))
            y,x=np.where(pixels[:,:,3]>0)
            base=24 if east else 25
            for front,mask in ((True,y>=base),(False,y<base)):
                lateral=.522-(23.5-x)/32 if east else (x-15.5)/32
                vertical=.1875+(15.5-y)/32 if east else .522-(y-9.5)/32
                _,paint=trace(nodes[None],np.c_[lateral[mask],(1.14-(y+.5-base)*.035 if front else -vertical)[mask]],highest=True,front=front)
                assert np.array_equal(paint,pixels[y[mask],x[mask]]),(model,i,front)
            frames.append(dict(model=model,pixels=len(x),frame=i))
        raw=f.read_bytes()
        doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
        tint=np.array(list(bytes.fromhex(m['referenceTint'][1:])))/255
        expected=np.where(tint<=.04045,tint/12.92,((tint+.055)/1.055)**2.4)
        for material in doc['materials']:
            if 'baseColorTexture' not in material['pbrMetallicRoughness']:
                continue
            factor=material['pbrMetallicRoughness'].get('baseColorFactor',[1,1,1,1])
            assert np.allclose(factor[:3],expected,atol=1e-6),(model,factor,expected)

    checks=[]
    rows=json.loads((GENERATED/'architecture-hunter-washroom.json').read_bytes())['placements']
    rows=[r for r in rows if 'Sink' in r['prototype']]
    neighbors={r['uid']:r['neighbors'] for r in rows}
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for u,n in nodes.items():
                model=n['extras']['modelId']
                if model not in models:
                    continue
                body=solids[u]
                contacts={}
                direction=next(d for d in ('East','South','North') if model.endswith(d))
                delta={'East':[1,0],'South':[0,1],'North':[0,-1]}[direction]
                wall,=[v['uid'] for v in neighbors[u] if v['delta']==delta and 'Wall' in v['prototype']]
                axis=0 if direction=='East' else 2
                order=[1,0,2] if axis==0 else [0,2,1]
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(u,k)
                    bearing=(span[:,:,axis]>=-2e-6)&(span[:,:,[order[0],order[2]]]>1e-6).all(axis=2)
                    if bearing.any():
                        contacts[k]=area(body[:,:,order],b[:,:,order],bearing)
                assert set(contacts)=={wall} and contacts[wall]>.003,(u,contacts,wall)
                checks.append(dict(path=path,uid=u,model=model,mode=mode,contacts=contacts,
                                   wall=wall,bottom=round(float(body[:,0,1].min()),6),
                                   missing=[v for v in neighbors[u] if v["uid"] not in nodes]))
    assert len(checks)==6 and len({r['uid'] for r in checks})==3
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-sinks-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
