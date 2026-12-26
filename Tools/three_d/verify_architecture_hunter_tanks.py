"""Verify actual Hunter cart gauges, frame tint, glass clearance and floor contact."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from author_architecture_hunter_tanks import FILL
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_tanks.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        water='Water' in model
        mask='watertank-2-5' if water else 'fueltank-2-3'
        for state in m['spriteStates']:
            f=out/(model+'.glb')
            nodes,trace=placed_meshes(f,standalone=True,scene_name=state)
            image=art.frame(m['referenceRsi'],state)
            if m['referenceRsi']!=FILL:
                image=image.copy()
                overlay=art.frame(FILL,mask)
                image.alpha_composite(overlay)
                raw=f.read_bytes()
                doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
                tint=np.array([0,100,200] if water else [102,0,0])/255
                expected=np.where(tint<=.04045,tint/12.92,((tint+.055)/1.055)**2.4)
                assert any(np.allclose(mat['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[:3],expected,atol=1e-6)
                           for mat in doc['materials'])
            pixels=np.asarray(image)
            y,x=np.where(pixels[:,:,3]>0)
            lift=.054 if model.endswith('RaisedDeck') else 0
            _,paint=trace(nodes[None],np.c_[(x-15.5)*.90/32,(29.5-y)/32+lift],front=True,highest=True)
            assert np.array_equal(paint,pixels[y,x]),(model,state)
            frames.append(dict(model=model,state=state,pixels=len(x)))
    rows=[r for r in json.loads((GENERATED/'architecture-hunter-appliances.json').read_bytes())['placements']
          if 'TankFull' in r['prototype']]
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in rows:
                if r['path']!=path:
                    continue
                u=r['uid']
                node=nodes[u]
                model=node['extras']['modelId']
                assert model.endswith('Window')==(u==204548)
                assert model.endswith('RaisedDeck')==(u==204541)
                dx,dy=map(float,models[model]['groundOffset'].split(','))
                x,y,_=r['world']
                assert np.allclose(node['translation'],[x+dx,0,-y-dy],rtol=0,atol=1e-6)
                body=solids[u]
                low=body[:,0,1].min()
                assert abs(low-(.054 if u==204541 else 0))<1e-6
                feet=body[np.abs(body[:,0,1]-low)<1e-6]
                assert len(feet)==2
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(u,k)
                    gap=-span.min(axis=2).max()
                    if gap<.2:
                        gaps[k]=round(float(gap),6)
                    if u==204541 and k==202492:
                        footprint=np.minimum(feet[:,None,1],b[None,:,1])-np.maximum(feet[:,None,0],b[None,:,0])
                        bearing=(footprint[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(low-b[None,:,1,1])<1e-6)
                        assert bearing.any(axis=1).all()
                if u==204541:
                    assert gaps[202492]==0
                if u==204548:
                    assert gaps[201899]>0 and gaps[200833]>0
                checks.append(dict(path=path,uid=u,model=model,mode=mode,gaps=gaps,bottom=round(float(low),6),
                                   missing=[n for n in r['neighbors'] if n['uid'] not in solids]))
    assert len(checks)==24
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-tanks-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
