"""Check stock prints and real support chains across the tables and racks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_transformers import build_context
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids

HOSTS={202320:202077,202321:204531,202322:204532,202323:202078,203783:202089,203784:204536,
       202324:202077,202325:202077,202326:202078,203782:202089}


def main(out,build):
    path='Content.CMU/Resources/Maps/CMU14/Ships/HunterShip/huntership.yml'
    header,records=scene.read_map(bm.ROOT/path)
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    if build:
        out.mkdir(exist_ok=True,parents=True)
        for model in bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_worktop_props.yml'):
            (out/(model['id']+'.glb')).write_bytes(bm.glb_bytes(model))
        build_context(out,path,header,records,{u:records[u] for u in HOSTS},catalog)
    art=Sources()
    rows=[]
    for mode in ('region','whole'):
        f=out/f'huntership-{mode}.glb'
        raw=f.read_bytes()
        nodes,trace=placed_meshes(f)
        solids={u:exported_solids(raw,{u:n})[u] for u,n in nodes.items()}
        graph={}
        for u,host in HOSTS.items():
            root=nodes[u]
            sprite=sprites[records[u]['prototype']]
            image=np.asarray(art.frame(sprite['sprite'],sprite['layers'][0]['state']))
            y,x=np.indices(image.shape[:2])
            _,paint=trace(root,np.c_[(x.ravel()-15.5)/32,(y.ravel()-15.5)/32],highest=True)
            assert np.array_equal(paint.reshape(image.shape),image),u
            offset=np.rint(32*np.array(scene.finite_vector(sprite.get('offset','0,0'))))/32
            pos=scene.finite_vector(records[u]['components']['Transform']['pos'])
            assert np.allclose(np.array(root['translation'])[[0,2]]*[1,-1],offset+pos,rtol=0,atol=1e-6)
            body=solids[u]
            contacts={}
            for k,peer in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],peer[None,:,1])-np.maximum(body[:,None,0],peer[None,:,0])
                assert not (span>1e-6).all(axis=2).any(),(u,k)
                bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-peer[None,:,1,1]-.002)<.00001)
                if bearing.any():
                    contacts[k]=round(float(np.prod(span[:,:,[0,2]][bearing],axis=1).sum()),7)
            graph[u]=contacts
            rows.append(dict(path=path,uid=u,mode=mode,host=host,contacts=contacts,
                             height=root['translation'][1],painted=int((image[:,:,3]>0).sum())))
        def rooted(u,host):
            return u==host or any(rooted(k,host) for k in graph.get(u,{}))
        for uid,host in HOSTS.items():
            assert rooted(uid,host),(uid,host,graph)
    assert [r|{'mode':'whole'} for r in rows[:10]]==rows[10:]
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-worktops-review.json').write_text(
        json.dumps(dict(placements=rows,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('--build',action='store_true')
    args=parser.parse_args()
    main(args.directory,args.build)
