"""Replay the saved lower Overwatch housing, hull pad and both terminal returns."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    survey=json.loads((GENERATED/'architecture-hunter-lower-overwatch.json').read_bytes())
    path=survey['path']
    header,records=scene.read_map(bm.ROOT/path)
    uid=survey['uid']
    peers=[p['uid'] for p in survey['placements'][0]['peers']]
    wanted={uid,*peers,104419,104420,104421}
    refs={records[u]['prototype'] for u in wanted}
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults=furniture_defaults(refs,catalog)
    models=[]
    for f in ['colony_architecture_walls.yml','colony_architecture_hunter_screen_groups.yml','colony_architecture_hunter_lower_overwatch.yml']:
        docs=list(bm.model_files(bm.WORLD_SOURCE/f))
        ids={m['id'] for _,group in docs for m in group if refs.intersection(m.get('sourcePrototypes',[]))}
        models.extend(bm.load_models(parsed_files=docs,scene_model_ids=ids))
    model,=(m for m in models if m['id']=='CMU3DHunterLowerOverwatch')
    snap={u:r for u,r in records.items() if u in wanted or r['prototype'].startswith(HULL) or {'Map','MapGrid'}.intersection(r['components'])}
    yy,xx=np.indices((32,32))
    points=np.c_[(xx.ravel()-15.5)/32,survey['centerElevation']+(15.5-yy.ravel())/32]
    source=Sources()
    rows=[]
    hashes={}
    def save(name,raw):
        file=out/name
        file.write_bytes(raw)
        hashes[name]=sha256(raw).hexdigest()
        return file
    file=save(model['id']+'.glb',bm.glb_bytes(model))
    delays=model['spriteStates']['overwatch']['delays']
    for i,delay in enumerate(delays):
        nodes,trace=placed_meshes(file,standalone=True,animation='overwatch',seconds=sum(delays[:i])+delay/2)
        _,colors=trace(nodes[None],points,front=True,highest=True)
        expected=np.asarray(source.frame(model['referenceRsi'],'overwatch',frame=i)).reshape(-1,4)
        mask=expected[:,3]>0
        assert np.array_equal(colors[mask],expected[mask]) and not colors[~mask,3].any()
    for mounted in (True,False):
        data=scene.build_scene(header,{u:r for u,r in snap.items() if mounted or u!=104420},catalog,models,defaults)
        data['map']['path']=path
        console,=(e for e in data['instances'] if e['id']==uid)
        if not mounted:
            assert not console.get('modelId') and 'hull' in console['unsupportedState']
            continue
        data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in wanted]
        assert console['modelId']==model['id']
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            nodes,trace=placed_meshes(save('lower-'+mode+'.glb',raw))
            assert set(nodes)==wanted
            boxes=exported_solids(raw,nodes)
            own=boxes[uid]
            peers_hit={}
            for u in wanted-{uid}:
                spans=np.minimum(own[:,None,1],boxes[u][None,:,1])-np.maximum(own[:,None,0],boxes[u][None,:,0])
                hits=int((spans>1e-6).all(axis=2).sum())
                if hits:
                    peers_hit[u]=hits
            node=nodes[uid]
            x,h,z=node['translation']
            assert np.allclose([x,h,-z],[26.5,0,66.5])
            back,_=trace(node,points,front=True,lowest=True)
            contacts={}
            for peer in survey['placements'][0]['peers']:
                u=peer['uid']
                indices=[i for group in peer['terminalFacePixelIndices'].values() for i in group]
                px,ph,pz=nodes[u]['translation']
                face,_=trace(nodes[u],points[indices]+[x-px,h-ph],front=True,highest=True)
                contacts[u]=int(np.isclose(back[indices]+z,face+pz,atol=1e-6,rtol=0).sum())
                assert contacts[u]==len(indices)==20
            pad=(xx.ravel()>=8)&(xx.ravel()<24)&(yy.ravel()>=9)&(yy.ravel()<17)
            px,ph,pz=nodes[104420]['translation']
            hull,_=trace(nodes[104420],points[pad]+[x-px,h-ph],front=True,highest=True)
            assert np.allclose(back[pad]+z,hull+pz,rtol=0,atol=1e-6)
            rows.append(dict(mode=mode,uid=uid,mount=104420,padSamples=int(pad.sum()),terminalContacts=contacts,solidIntersections=peers_hit))
    assert rows[0]|{'mode':'whole'}==rows[1]
    report=dict(path=path,placements=rows,checkedFrames=len(delays),missingMountSuppressed=True,exports=hashes)
    (GENERATED/'architecture-hunter-lower-overwatch-review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
