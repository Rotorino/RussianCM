"""Measure actual table stacks and vessel bearings in both placed exports."""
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
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_settings.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        scale={'tray':.60,'plate':.62,'fork':.43,'spoon':.43,'knife':.41,'xenomeatpie':.56,'xenobreadslice':.58}[state]
        width=.78 if model.endswith('FoodPlateTraySouthOffset0x4') else scale
        f=out/(model+'.glb')
        nodes,trace=placed_meshes(f,standalone=True,scene_name=state)
        pixels=np.array(art.frame(m['referenceRsi'],state))
        y,x=np.where(pixels[:,:,3]>0)
        _,paint=trace(nodes[None],np.c_[(x-15.5)*width/32,(y-15.5)*scale/32],highest=True)
        assert np.array_equal(paint,pixels[y,x]),model
        raw=f.read_bytes()
        doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
        tint=np.array(list(bytes.fromhex(m['referenceTint'][1:])))/255
        expected=np.where(tint<=.04045,tint/12.92,((tint+.055)/1.055)**2.4)
        for material in doc['materials']:
            factor=material['pbrMetallicRoughness'].get('baseColorFactor',[1,1,1,1])
            assert np.allclose(factor[:3],expected,atol=1e-6),(model,factor,expected)
        frames.append(dict(model=model,pixels=len(x)))
    checks=[]
    for path in sorted({r['path'] for r in json.loads((GENERATED/'architecture-hunter-place-settings.json').read_bytes())['placements']}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for u,n in nodes.items():
                model=n['extras']['modelId']
                if model not in models and not model.startswith('CMU3DHunterBarProp'):
                    continue
                body=solids[u]
                contacts={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(u,k)
                    bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-b[None,:,1,1])<=.002002)
                    if bearing.any():
                        contacts[k]=round(area(body,b,bearing),5)
                assert contacts and n['translation'][1]>.86,(u,contacts,n['translation'])
                if u in (203802,203803,203815,203816,203825,203827):
                    assert contacts.get(203882,0)>.006,(u,contacts)
                checks.append(dict(path=path,uid=u,model=model,mode=mode,contacts=contacts,
                                   bottom=round(n['translation'][1],6),primary=model in models))
    assert sum(r['primary'] for r in checks)==112
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-settings-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
