"""Replay each transformer on its two saved machinery rows in both mesh modes."""
import argparse
from hashlib import sha256
import json
import struct
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_transformers import build_context
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids,verify_surface_tint


def vent_fit(out):
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    vent_models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_generator_vents.yml')
    bindings={ref:m for m in vent_models for ref in m['sourcePrototypes']}
    vents=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    vents=[v for v in vents if v['prototype'] in bindings]
    art=Sources()
    hashes={}
    for model in vent_models:
        f=out/(model['id']+'.glb')
        data=bm.glb_bytes(model)
        f.write_bytes(data)
        hashes[f.name]=sha256(data).hexdigest()
    rows=[]
    for path in sorted({v['path'] for v in vents}):
        local=[v for v in vents if v['path']==path]
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            raw=f.read_bytes()
            hashes[f.name]=sha256(raw).hexdigest()
            nodes,trace=placed_meshes(f)
            for v in local:
                uid=v['uid']
                node=nodes[uid]
                model=bindings[v['prototype']]
                assert node['extras']['modelId']==model['id']
                src=sprites[v['prototype']]
                im=np.asarray(art.frame(src['sprite'],'terminal',1))
                yy,xx=np.where(im[:,:,3]>0)
                rays=np.c_[(xx-15.5)/32,(yy-15.5)/32]
                _,color=trace(node,rays,highest=True)
                expected=im[yy,xx]
                verify_surface_tint(json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]]),node,src['layers'][0]['color'])
                assert np.array_equal(color,expected)
                low,_=trace(node,rays,lowest=True)
                x,h,z=node['translation']
                assert np.allclose([x,-z],np.array(v['position'])+np.rint(np.array(v['spriteOffset'])*32)/32,rtol=0,atol=1e-6)
                boxes=exported_solids(raw,{uid:node})[uid]
                contacts={}
                overlaps={}
                for other,peer in nodes.items():
                    px,ph,pz=peer['translation']
                    if other==uid or abs(px-x)>2 or abs(pz-z)>2:
                        continue
                    b=exported_solids(raw,{other:peer})[other]
                    spans=np.minimum(boxes[:,None,1],b[None,:,1])-np.maximum(boxes[:,None,0],b[None,:,0])
                    if (hits:=int((spans>1e-6).all(axis=2).sum())):
                        overlaps[other]=hits
                    high,_=trace(peer,rays+[x-px,z-pz],highest=True)
                    if (hits:=int(np.isclose(low+h,high+ph,rtol=0,atol=1e-6).sum())):
                        contacts[other]=hits
                assert contacts and not overlaps, (path, uid, contacts, overlaps)
                rows.append(dict(path=path,uid=uid,mode=mode,model=model['id'],painted=len(xx),
                                 bearingSamples=contacts,solidIntersections=overlaps))
    assert len(rows)==24 and [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-generator-vent-fit.json').write_text(json.dumps(dict(placements=rows,exports=hashes),indent=2)+'\n',encoding='utf-8')


def main(out,vents):
    out.mkdir(exist_ok=True,parents=True)
    report=json.loads((GENERATED/'architecture-hunter-transformers.json').read_bytes())
    sites=[r for r in report['placements'] if r['mode']=='region']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    model,=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_transformers.yml')
    exported=bm.glb_bytes(model)
    model_file=out/(model['id']+'.glb')
    model_file.write_bytes(exported)
    hashes={model_file.name:sha256(exported).hexdigest()}
    art=Sources()
    stock=np.array(art.frame(model['referenceRsi'],'transformer'))
    yy,xx=np.where(stock[:,:,3]>0)
    paint=stock[yy,xx].copy()
    rays=np.c_[(xx-31.5)/32,(yy-31.5)/32]
    rows=[]
    for path in sorted({s['path'] for s in sites}):
        header,records=scene.read_map(bm.ROOT/path)
        subset=[s for s in sites if s['path']==path]
        build_context(out,path,header,records,{s['uid']:records[s['uid']] for s in subset},catalog)
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            raw=f.read_bytes()
            hashes[f.name]=sha256(raw).hexdigest()
            nodes,tr=placed_meshes(f)
            for s in subset:
                u=s['uid']
                n=nodes[u]
                assert n['extras']['modelId']==model['id']
                x,h,z=n['translation']
                assert np.allclose([x,-z],np.array(s['position'])+.5) and h==0
                _,colors=tr(n,rays,highest=True)
                verify_surface_tint(json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]]),n,'#c0baae')
                assert np.array_equal(colors,paint),(u,colors[0],paint[0])
                low,_=tr(n,rays,lowest=True)
                boxes=exported_solids(raw,{u:n})[u]
                contacts={}
                intersections={}
                for other,peer in nodes.items():
                    if other==u:
                        continue
                    px,ph,pz=peer['translation']
                    if abs(px-x)>2.5 or abs(pz-z)>2.5:
                        continue
                    nearby=exported_solids(raw,{other:peer})[other]
                    overlap=np.minimum(boxes[:,None,1],nearby[None,:,1])-np.maximum(boxes[:,None,0],nearby[None,:,0])
                    hits=int((overlap>1e-6).all(axis=2).sum())
                    if hits:
                        intersections[other]=hits
                    high,_=tr(peer,rays+[x-px,z-pz],highest=True)
                    samples=int(np.isclose(low+h,high+ph,atol=1e-6,rtol=0).sum())
                    if samples:
                        contacts[other]=samples
                assert contacts and not intersections, (path, u, contacts, intersections)
                rows.append(dict(path=path,uid=u,mode=mode,sourcePixels=len(paint),contacts=contacts,
                                 solidIntersections=intersections,ventNeighbors=list(s['vents'])))
    assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-transformer-fit.json').write_text(json.dumps(dict(placements=rows,exports=hashes),indent=2)+'\n',encoding='utf-8')
    if vents:
        vent_fit(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--vents',action='store_true')
    args=parser.parse_args()
    main(args.out,args.vents)
