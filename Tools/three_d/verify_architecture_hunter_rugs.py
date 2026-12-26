"""Verify the saved perimeter sections, tints, adjacent floor relief and room props."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_hunter_rugs import OUTPUT
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def paint(file,node,trace,model,art):
    raw=file.read_bytes()
    doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    surface=model['parts'][0]['surface']
    matches=[v for v in doc['materials'] if surface in v['name']]
    assert matches
    for item in matches:
        factor=np.array(item['pbrMetallicRoughness']['baseColorFactor'])
        rgb=1.055*factor[:3]**(1/2.4)-.055
        assert np.array_equal(np.round(255*rgb),[117,110,106]) and factor[3]==1
    a=np.asarray(art.frame(model['referenceRsi'],model['referenceState'],model['referenceDirection']))
    y,x=np.indices((32,32))
    z,rgba=trace(node,np.c_[(x.ravel()-15.5)/32,(y.ravel()-15.5)/32],highest=True)
    assert np.allclose(z,.006) and np.array_equal(rgba.reshape(a.shape),a)


def main(out):
    models={m['id']:m for _,group in bm.model_files(OUTPUT) for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    for name,m in models.items():
        file=out/(name+'.glb')
        nodes,trace=placed_meshes(file,standalone=True)
        paint(file,nodes[None],trace,m,art)
    rows=json.loads((GENERATED/'architecture-hunter-rugs.json').read_bytes())['placements']
    checks=[]
    for mode in ('region','whole'):
        file=out/f'huntership_lower-{mode}.glb'
        nodes,trace=placed_meshes(file)
        solids=bounds(file.read_bytes())
        for r in rows:
            u=r['uid']
            n=nodes[u]
            m=models[n['extras']['modelId']]
            assert r['prototype'] in m['sourcePrototypes']
            x,y,yaw=r['world']
            assert yaw==0 and np.allclose(n['translation'],[x,0,-y])
            paint(file,n,trace,m,art)
            body=solids[u]
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-1e-6,(u,k,nodes[k]['extras']['modelId'],gap)
                gaps[k]=round(float(gap),6)
            touching=[j['uid'] for j in rows if abs(x-j['world'][0])+abs(y-j['world'][1])==1]
            assert len(touching)==2 and all(gaps[k]==0 for k in touching)
            checks.append(dict(path=r['path'],mode=mode,uid=u,model=m['id'],gaps=gaps,touching=touching,
                               missing=[i for i in r['neighbors'] if i['uid'] not in nodes]))
    assert len(checks)==24 and [r|{'mode':'whole'} for r in checks[:12]]==checks[12:]
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-rugs-review.json').write_text(
        json.dumps(dict(placements=checks,exports=hashes,pixelsPerTile=1024),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    main(args.out)
