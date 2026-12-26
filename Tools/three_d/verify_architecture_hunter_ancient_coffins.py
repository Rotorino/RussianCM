"""Check both private scene exports of all ten sarcophagus assemblies against the stock layers and deck."""
import argparse,json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np

import build_models as bm
import inventory,scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from author_architecture_hunter_ancient_coffins import PLINTH
from measure_architecture_hunter_coffin_deck import MAP,P
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def main(out):
    out.mkdir(exist_ok=True,parents=True);art=Sources()
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes());h,recs=scene.read_map(bm.ROOT/MAP)
    coffins=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_ancient_coffins.yml')
    by_ref={ref:m for m in coffins for ref in m.get('sourcePrototypes',[])}
    targets={u:r for u,r in recs.items() if r['prototype'] in by_ref};assert len(targets)==20
    def pos(r):return np.asarray(scene.finite_vector(r['components']['Transform']['pos']))
    centers=np.array([pos(r) for r in targets.values()])
    near={u:r for u,r in recs.items() if 'pos' in r['components'].get('Transform',{}) and
          np.any(np.max(abs(centers-pos(r)),axis=1)<=2.01)}
    types={r['prototype'] for r in near.values() if r['prototype']}
    files=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_deck.yml'))
    ids={m['id'] for _,group in files for m in group if types.intersection(m.get('sourcePrototypes',[]))}
    models=coffins+bm.load_models(parsed_files=files,scene_model_ids=ids)
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defs={k:inventory.component_map(resolver.resolve(k)) for k in types}
    recs={u:r for u,r in recs.items() if u in near or 'Map' in r['components'] or 'MapGrid' in r['components']}
    data=scene.build_scene(h,recs,catalog,models,defs);data['map']['path']=MAP;data['tiles']=[]
    data['instances']=[e for e in data['instances'] if e.get('modelId')]
    checks=[];problems=[]
    yy,xx=np.mgrid[:64,:64];pts=np.c_[(xx.ravel()-31.5)/32,(yy.ravel()-31.5)/32]
    for mode in ('region','whole'):
        raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
        file=out/(mode+'.glb');file.write_bytes(raw);roots,trace=placed_meshes(file)
        for u,r in targets.items():
            m=by_ref[r['prototype']];n=roots[u]
            expected=np.asarray(art.frame(m['referenceRsi'],m['referenceState'],m['referenceDirection'])).reshape(-1,4)
            mask=expected[:,3]>0;upper,paint=trace(n,pts,highest=True);lower,_=trace(n,pts[mask],lowest=True)
            assert np.array_equal(paint[mask],expected[mask]) and not paint[~mask,3].any(),u
            support=np.zeros(mask.sum()); overlap={}
            for other,host in roots.items():
                if other==u:continue
                delta=np.asarray(host['translation'])-n['translation']
                if max(abs(delta[[0,2]]))>2.2:continue
                coords=pts[mask]-delta[[0,2]]
                hi,_=trace(host,coords,highest=True);lo,_=trace(host,coords,lowest=True)
                crossed=np.minimum(hi,upper[mask])-np.maximum(lo,lower)>1e-5
                if crossed.any():overlap[other]=int(crossed.sum())
                below=hi<=lower+1e-5;support[below]=np.maximum(support[below],hi[below])
            contact=int(np.isclose(lower,support,atol=.00001).sum())
            checks.append(dict(uid=u,mode=mode,stockPixels=int(mask.sum()),supportPixels=contact,overlaps=overlap))
            if overlap or not contact:problems.append(checks[-1])
    assets={}
    for m in coffins:
        raw=bm.glb_bytes(m);file=out/(m['id']+'.glb');file.write_bytes(raw);assets[file.name]=sha256(raw).hexdigest()
    (out/'review.json').write_text(json.dumps(dict(snapshot=assets,placements=checks,problems=problems),indent=2)+'\n')
    print(len(checks),'placement checks;',len(problems),'require follow-up')
    assert not problems


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('out',type=Path);main(parser.parse_args().out)
