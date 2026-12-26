"""Measure actual folded bedding and case bearings in both placed exports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from verify_architecture_ship_computers import area


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_bedrolls.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        state=m['referenceState']
        f=out/(model+'.glb')
        nodes,trace=placed_meshes(f,standalone=True)
        pixels=np.array(art.frame(m['referenceRsi'],state))
        y,x=np.where(pixels[:,:,3]>0)
        _,paint=trace(nodes[None],np.c_[(x-15.5)*.68/32,(y-15.5)/32],highest=True)
        assert np.array_equal(paint,pixels[y,x]),model
        assert m['folded']
        frames.append(dict(model=model,pixels=len(x)))
    checks=[]
    rows=json.loads((GENERATED/'architecture-hunter-bedrolls.json').read_bytes())['placements']
    neighbors={r['uid']:r['neighbors'] for r in rows}
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for u,n in nodes.items():
                model=n['extras']['modelId']
                if model not in models and u!=101802:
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
                if u==101802:
                    assert contacts.get(101916,0)>0 and np.isclose(n['translation'][1],.8145), (u,contacts,n['translation'])
                else:
                    assert sum(contacts.values())>.04 and n['translation'][1]>=.75,(u,contacts)
                checks.append(dict(path=path,uid=u,model=model,mode=mode,contacts=contacts,
                                   bottom=round(n['translation'][1],6)))
    assert len(checks)==14 and len({r['uid'] for r in checks})==7
    # Do not accept a physically touching stack with the strapped case on top.
    bearings={101802:101916,103822:101802,103826:103822,103825:103826,
              103824:101917,103827:103824,103823:103827}
    for row in checks:
        assert row['contacts'].get(bearings[row['uid']],0)>0,row
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-bedrolls-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
