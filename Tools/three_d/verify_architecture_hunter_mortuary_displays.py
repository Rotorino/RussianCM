"""Replay the complete Hunter mortuary display group, including loss of a supporting case."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids, verify_surface_tint


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    rows=json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    props={p['uid']:(p,r) for r in rows for p in r['projectedProps']}
    host_ids={r['uid'] for r in rows}
    all_ids=host_ids|props.keys()
    path,={r['path'] for r in rows}
    header,records=scene.read_map(bm.ROOT/path)
    records={u:r for u,r in records.items() if u in all_ids or 'MapGrid' in r['components'] or 'Map' in r['components']}
    refs={records[u]['prototype'] for u in all_ids}
    models=[]
    for name in ('hunter_mortuary_cases','hunter_mortuary_props','hunter_gallery_trophies'):
        files=list(bm.model_files(bm.WORLD_SOURCE/('colony_architecture_'+name+'.yml')))
        models+=bm.load_models(parsed_files=files,scene_model_ids={
            m['id'] for _,group in files for m in group if refs.intersection(m.get('sourcePrototypes',[]))})
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults={ref:inventory.component_map(resolver.resolve(ref)) for ref in refs}
    checks=[]
    snapshots={}
    art=Sources()
    for stage in ('saved','open','without-cases'):
        snapshot=deepcopy(records)
        if stage=='open':
            for u in host_ids:
                snapshot[u]['components']['EntityStorage']={'type':'EntityStorage','open':True}
                snapshot[u]['componentTypes']=[*snapshot[u]['componentTypes'],'EntityStorage']
        if stage=='without-cases':
            for u in host_ids:
                del snapshot[u]
        data=scene.build_scene(header,snapshot,catalog,models,defaults)
        data['map']['path']=path
        data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in all_ids]
        for e in data['instances']:
            assert e['matchKind']=='exact' and e['modelId'], (e['id'],e.get('unsupportedState'),e.get('baseModelId'))
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/(stage+'-'+mode+'.glb')
            file.write_bytes(raw)
            size,=struct.unpack_from('<I',raw,12)
            document=json.loads(raw[20:20+size])
            nodes,trace=placed_meshes(file)
            assert set(nodes)==(set(props) if stage=='without-cases' else all_ids)
            solids=exported_solids(raw,nodes)
            for uid,(prop,row) in props.items():
                root=nodes[uid]
                if prop['state']=='pred_mask1_ebony':
                    if stage!='without-cases':
                        item,case=solids[uid],solids[row['uid']]
                        spans=np.minimum(item[:,None,1],case[None,:,1])-np.maximum(item[:,None,0],case[None,:,0])
                        distance=float(np.linalg.norm(np.maximum(-spans,0),axis=2).min())
                        assert abs(distance-.22875)<.00002
                    continue
                sp=defaults[prop['prototype']]['Sprite']
                layer,=sp['layers']
                tint=layer.get('color','#FFFFFF')
                verify_surface_tint(document,root,tint)
                stock=np.asarray(art.frame(sp['sprite'],layer['state']))
                h,w=stock.shape[:2]
                yy,xx=np.indices((h,w))
                pts=np.c_[((xx-(w-1)/2)/32).ravel(),((yy-(h-1)/2)/32).ravel()]
                _,rgba=trace(root,pts,highest=True)
                mask=stock[:,:,3].ravel()>0
                assert np.array_equal(stock.reshape(-1,4)[mask],rgba[mask]) and not rgba[~mask,3].any()
                y=root['translation'][1]
                assert abs(y-(0 if stage=='without-cases' else .7))<.00002,(uid,mode,stage,y)
                contact=0
                if stage!='without-cases':
                    item,case=solids[uid],solids[row['uid']]
                    spans=np.minimum(item[:,None,1],case[None,:,1])-np.maximum(item[:,None,0],case[None,:,0])
                    assert not (spans>1e-6).all(axis=2).any()
                    resting=(spans[:,:,0]>1e-6)&(spans[:,:,2]>1e-6)&np.isclose(item[:,None,0,1],case[None,:,1,1],atol=1e-6)
                    contact=float((spans[:,:,0]*spans[:,:,2])[resting].sum())
                    assert abs(contact-{'predknife':179,'duelling_knife':121,'spearhunter':120}[prop['state']]/1024)<1e-6
                checks.append(dict(path=path,uid=uid,host=row['uid'],stage=stage,mode=mode,height=y,contactArea=round(contact,8),pixels=int(mask.sum())))
            snapshots[file.name]=sha256(raw).hexdigest()
    for m in models:
        if m['id'].startswith('CMU3DHunterMortuaryDisplay'):
            f=out/(m['id']+'.glb')
            raw=bm.glb_bytes(m)
            f.write_bytes(raw)
            snapshots[f.name]=sha256(raw).hexdigest()
    (out/'review.json').write_text(json.dumps(dict(placements=checks,snapshot=snapshots),indent=2)+'\n')
    print(len(checks),'saved display placements and support-removal checks')


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    main(p.parse_args().out)
