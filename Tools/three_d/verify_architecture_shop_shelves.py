"""Check the saved wall shelf faces against stock artwork and both exports against their backing walls."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from shop_contact_review import intersections, mesh_parts, verify_baked_triangles
from verify_architecture_printed_mounts import read_mount_cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neighbors',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    rows = [r for r in json.loads(args.neighbors.read_bytes()) if r['prototype']=='ShelfMetal']
    assert len(rows)==8 and len({r['path'] for r in rows})==1
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    path = bm.ROOT/rows[0]['path']
    header, records = read_mount_cells(path,rows,inv)
    refs = {r['prototype'] for r in records.values() if r['prototype']}
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs}
    files = [group for name in ('garrison_models.yml','colony_architecture_shop_shelves.yml')
             for group in bm.model_files(bm.WORLD_SOURCE/name)]
    ids = {'CMU3DShopWallShelfMetal','CMU3DHybrisaWall'}
    lib = bm.load_models(parsed_files=files,scene_model_ids=ids)
    sc = scene.build_scene(header,records,{**inv,'prototypes':[p for p in inv['prototypes'] if p['id'] in refs]},lib,defaults)
    sc['map']['path'] = str(path)
    sc['tiles'] = []
    shelves = {r['uid'] for r in rows}
    sc['instances'] = [e for e in sc['instances'] if e['id'] in shelves or e['prototype']=='RMCWallHybrisa']
    entries = {e['id']:e for e in sc['instances']}
    model = next(m for m in lib if m['id']=='CMU3DShopWallShelfMetal')
    source = Sources().frame(model['referenceRsi'],'base')
    original = np.asarray(source).reshape(-1,4)
    samples = np.array([((x-15.5)/32,1+(source.getbbox()[3]-y-.5)/32) for y in range(32) for x in range(32)])
    results = []
    (args.output/'shelf-placements.json').write_text(json.dumps([entries[uid] for uid in sorted(shelves)],indent=2))
    for whole,name in ((False,'region'),(True,'whole')):
        raw,_ = export_region(sc,lib,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
        file = args.output/('TartarusPrison-'+name+'.glb')
        file.write_bytes(raw)
        roots,trace = placed_meshes(file)
        assert shelves.issubset(roots)
        if whole:
            verify_baked_triangles(region,file)
        else:
            region = file
            parts = mesh_parts(file)
        for uid in sorted(shelves):
            e = entries[uid]
            assert e['matchKind']=='exact' and e.get('backWallMount') in roots, (uid,e)
            source_yaw = float(records[uid]['components']['Transform']['rot'].split()[0])
            assert abs(math.remainder(e['renderYaw']-source_yaw,math.tau)) < 1e-6
            room = ':inside-wall' in str(e.get('geometryKey'))
            root = dict(roots[uid])
            q = root.pop('rotation')
            assert abs(math.remainder(2*math.atan2(q[1],q[3])-source_yaw,math.tau)) < 1e-6
            xy = samples.copy()
            if room:
                xy[:,0] *= -1
            _,rgba = trace(root,xy,front=True,lowest=room,highest=not room)
            incorrect = (original[:,3]!=rgba[:,3]) | ((original[:,3]>0) & (original!=rgba).any(axis=1))
            assert not incorrect.any(), (uid,room,int(incorrect.sum()),e.get('geometryKey'))
            if not whole:
                hits = [(other,intersections(parts[uid],shapes)) for other,shapes in parts.items() if other!=uid]
                assert not any(h for _,h in hits), (uid,[(k,h[:1]) for k,h in hits if h])
                backing = parts[e['backWallMount']]
                gap = min(np.linalg.norm(np.maximum(0,np.maximum(a[2]-b[3],b[2]-a[3])))
                          for a in parts[uid] for b in backing)
                assert abs(gap-.01)<1e-6, (uid,gap)
                results.append(dict(uid=uid,anchor=e['position'],yaw=e['renderYaw'],wallMount=e.get('backWallMount'),
                                    roomSide=room,backingGap=round(float(gap),6),stockPixels=int((original[:,3]>0).sum())))
    payload = bm.glb_bytes(model)
    snapshot = args.output.parent/('metal-shelf-'+sha256(payload).hexdigest()[:12])
    snapshot.mkdir(exist_ok=True)
    asset = snapshot/(model['id']+'.glb')
    if asset.exists():
        assert asset.read_bytes()==payload
    else:
        asset.write_bytes(payload)
    (args.output/'verified.json').write_text(json.dumps(results,indent=2))
    print(snapshot,len(results),'shelves')


if __name__=='__main__':
    main()
