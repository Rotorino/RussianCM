"""Verify the saved Hunter shelf piles as solid meshes and trace each item's supports."""
import argparse,json,struct
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np

import build_models as bm
import inventory,scene
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_hunter_shelf_equipment import RACK
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def verify_surface_tint(document, root, source_color):
    red, green, blue, alpha = bm.rgba(source_color)
    expected = [bm.linear(red), bm.linear(green), bm.linear(blue), alpha]
    pending = [root]
    while pending:
        node = pending.pop()
        pending.extend(document['nodes'][i] for i in node.get('children', []))
        if 'mesh' not in node:
            continue
        for primitive in document['meshes'][node['mesh']]['primitives']:
            material = document['materials'][primitive['material']]['pbrMetallicRoughness']
            assert 'baseColorTexture' in material and 'COLOR_0' not in primitive['attributes']
            assert np.allclose(material.get('baseColorFactor', [1, 1, 1, 1]), expected,
                               rtol=0, atol=1e-6), (root['extras']['savedUid'], source_color)


def exported_solids(raw,nodes):
    """Read every cuboid from its actual glTF position buffer, including batched primitives."""
    size,=struct.unpack_from('<I',raw,12)
    doc=json.loads(raw[20:20+size]);buf=memoryview(raw)[28+size:]
    cache={}
    def boxes(node):
        found=[]
        for prim in doc['meshes'][node['mesh']]['primitives']:
            a=doc['accessors'][prim['attributes']['POSITION']];bv=doc['bufferViews'][a['bufferView']]
            assert a['componentType']==5126 and not bv.get('byteStride') and a['count']%24==0
            pos=np.frombuffer(buf,dtype='<f4',count=a['count']*3,offset=bv.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,24,3)
            vertices=pos*node.get('scale',[1,1,1])
            found.append(np.stack((vertices.min(axis=1),vertices.max(axis=1)),axis=1))
        return np.concatenate(found)
    result={}
    for uid,n in nodes.items():
        k=n['extras']['modelId']
        if k not in cache:
            if 'mesh' in n:local=boxes(n)
            else:
                pieces=[]
                for c in n['children']:
                    child=doc['nodes'][c]
                    assert np.allclose(child.get('rotation',[0,0,0,1]),[0,0,0,1])
                    pieces.append(boxes(child)+child.get('translation',[0,0,0]))
                local=np.concatenate(pieces)
            cache[k]=local
        result[uid]=cache[k]+n['translation']
    return result


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_shelf_equipment.yml')
    rack_models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_rack.yml')
    by_ref={m['referencePrototype']:m for m in models}
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    source_sprites = {r['id']: r['sprite'] for r in catalog['prototypes'] if r['id'] in by_ref}
    gallery=json.loads((GENERATED/'architecture-hunter-gallery-inventory.json').read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defs={k:inventory.component_map(resolver.resolve(k)) for k in set(by_ref)|{RACK}}
    art=Sources();checks=[]

    for path in sorted({r['path'] for r in gallery['racks']}):
        h,records=scene.read_map(bm.ROOT/path)
        rackids={r['uid'] for r in gallery['racks'] if r['path']==path and r['prototype']==RACK}
        active={u for u,r in records.items() if r['prototype'] in by_ref}|rackids
        rec={u:r for u,r in records.items() if u in active or 'Map' in r['components'] or 'MapGrid' in r['components']}
        data=scene.build_scene(h,rec,catalog,models+rack_models,defs); data['map']['path']=path;data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in active]
        missing=[(e['prototype'],e.get('unsupportedState'),e.get('matchKind')) for e in data['instances'] if not e.get('modelId')]
        assert not missing,missing[:14]
        for mode in ('region','whole'):
            raw,_=export_region(data,models+rack_models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/(Path(path).stem+'-'+mode+'.glb');file.write_bytes(raw)
            json_size, = struct.unpack_from('<I', raw, 12)
            document = json.loads(raw[20:20+json_size])
            roots,trace=placed_meshes(file); solids=defaultdict(list); contacts=defaultdict(set); violations=defaultdict(set)
            count=defaultdict(int); cache={}
            assert set(roots)==active,(path,sorted(active-set(roots))[:8])
            for uid,node in roots.items():
                model=node['extras']['modelId'];ref=rec[uid]['prototype'];x,z,y=node['translation']
                if uid not in rackids:
                    sprite = source_sprites[ref]
                    layer, = sprite['layers']
                    assert bm.rgba(sprite.get('color', '#FFFFFF')) == (1, 1, 1, 1)
                    verify_surface_tint(document, node, layer.get('color', '#FFFFFF'))
                assert not node.get('rotation') or np.allclose(node['rotation'],[0,0,0,1])
                if model not in cache:
                    w=h=32
                    if uid not in rackids:
                        m=by_ref[ref];w,h=art.frame(m['referenceRsi'],m['referenceState']).size
                    yy,xx=np.mgrid[:h,:w];points=np.c_[(xx.ravel()-(w-1)/2)/32,(yy.ravel()-(h-1)/2)/32]
                    top,rgba=trace(node,points,highest=True);bottom,_=trace(node,points,lowest=True)
                    if uid not in rackids:
                        m=by_ref[ref];expected=np.array(art.frame(m['referenceRsi'],m['referenceState'])).reshape(-1,4)
                        mask=expected[:,3]>0
                        assert np.array_equal(rgba[:,3],expected[:,3]),model
                        assert np.array_equal(expected[mask],rgba[mask]),model
                    cache[model]=top,bottom,w,h
                top,bottom,w,h=cache[model]
                for i in np.where(np.isfinite(top))[0]:
                    solids[round(x*32)+i%w-w//2,round(y*32)+i//w-h//2].append((bottom[i]+z,top[i]+z,uid))
                    count[uid]+=1
            geometry=exported_solids(raw,roots)
            support_area=defaultdict(float)
            for uid in active-rackids:
                item=geometry[uid]
                for other,host in geometry.items():
                    if uid==other:continue
                    delta=np.array(roots[uid]['translation'])-roots[other]['translation']
                    if max(abs(delta[[0,2]]))>2.1:continue
                    overlap=np.minimum(item[:,None,1,:],host[None,:,1,:])-np.maximum(item[:,None,0,:],host[None,:,0,:])
                    area=np.maximum(overlap[:,:,0],0)*np.maximum(overlap[:,:,2],0)
                    common=area>1e-10
                    if not common.any():continue
                    gap=item[:,None,0,1]-host[None,:,1,1]
                    contact=common & np.isclose(gap,.002,atol=.00002)
                    if contact.any():
                        contacts[uid].add(other);support_area[uid]+=float(area[contact].sum())
                    if (common & (overlap[:,:,1]>.0002) & (overlap[:,:,0]>.0001) & (overlap[:,:,2]>.0001)).any():
                        violations[uid].add(other)
            @lru_cache(None)
            def supported(u):
                return u in rackids or any(supported(k) for k in contacts[u])
            for u in sorted(active-rackids):
                checks.append(dict(path=path,uid=u,mode=mode,stockPixels=count[u],rootedOnRack=supported(u),
                                   contacts=sorted(contacts[u]),supportArea=round(support_area[u],8),intersections=sorted(violations[u]),height=roots[u]['translation'][1]))
    assets={}
    for m in models:
        raw=bm.glb_bytes(m);file=out/(m['id']+'.glb');file.write_bytes(raw);assets[file.name]=sha256(raw).hexdigest()
    bad=[r for r in checks if not r['rootedOnRack'] or r['intersections']]
    (out/'review.json').write_text(json.dumps(dict(snapshot=assets,placements=checks,problems=bad),indent=2)+'\n')
    print(len(checks),'placed checks;',len(bad),'contacts to review')
    assert not bad


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('out',type=Path);main(parser.parse_args().out)
