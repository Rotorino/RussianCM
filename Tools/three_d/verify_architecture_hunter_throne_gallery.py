"""Export and verify the installed throne-side skull jointly with the seat, crown and hull."""
from hashlib import sha256
import json

import numpy as np

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from export_scene import export_region
from measure_architecture_hunter_gallery import source_points
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_throne_skull import UID, THRONE
from verify_architecture_hunter_shelf_equipment import exported_solids


def throne_clearance(raw, nodes):
    selected = {u: nodes[u] for u in (UID, *THRONE)}
    for node in selected.values():
        assert np.allclose(node.get('rotation', [0, 0, 0, 1]), [0, 0, 0, 1])
    boxes = exported_solids(raw, selected)
    skull = boxes[UID]
    result = {}
    for u in THRONE:
        throne = boxes[u]
        gap = np.maximum(skull[:, None, 0] - throne[None, :, 1], throne[None, :, 0] - skull[:, None, 1])
        distance = float(np.min(np.linalg.norm(np.maximum(gap, 0), axis=2)))
        assert distance > 0
        result[u] = round(distance, 6)
    return result


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    rows = json.loads((GENERATED / 'architecture-hunter-gallery-inventory.json').read_bytes())['mounts']
    target, = [r for r in rows if r['uid'] == UID]
    path = target['path']
    header, records = scene.read_map(bm.ROOT / path)
    ids = {UID, *THRONE, *(h['uid'] for h in target['hosts'])}
    refs = {records[u]['prototype'] for u in ids}
    models = []
    for name in ('hunter_throne_skull', 'hunter_throne', 'walls'):
        files = list(bm.model_files(bm.WORLD_SOURCE / ('colony_architecture_' + name + '.yml')))
        models += bm.load_models(parsed_files=files, scene_model_ids={
            m['id'] for _, group in files for m in group if refs.intersection(m.get('sourcePrototypes', []))})
    catalog = json.loads((GENERATED / 'all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    defaults = {ref: inventory.component_map(resolver.resolve(ref)) for ref in refs}
    neighborhood = {u:r for u,r in records.items() if u in ids or r['prototype'].startswith('CMUHunterShipWallTurfClosedWallHuntership')
                    or 'Map' in r['components'] or 'MapGrid' in r['components']}
    data = scene.build_scene(header, neighborhood, catalog, models, defaults)
    data['map']['path'] = path
    data['instances'] = [e for e in data['instances'] if e['id'] in ids]
    data['tiles'] = []
    stock = np.asarray(Sources().frame(target['source'], target['state'])).reshape(-1,4)
    mask = stock[:,3] > 0
    points = source_points(0,0,1)
    checks = []
    for mode in ('region','whole'):
        raw,_ = export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
        dest = out / (mode+'.glb')
        dest.write_bytes(raw)
        nodes,trace = placed_meshes(dest)
        assert set(nodes) == ids
        skull = nodes[UID]
        assert skull['extras']['matchKind']=='exact' and np.allclose(skull['translation'],[45.5,0,-18.5])
        _,rgba=trace(skull,points,front=True,highest=True)
        assert np.array_equal(stock[mask],rgba[mask]) and not rgba[~mask,3].any()
        back,_=trace(skull,points[mask],front=True,lowest=True)
        hull=np.full(len(back),-np.inf)
        for host in target['hosts']:
            n=nodes[host['uid']]
            d=np.array(n['translation'])-skull['translation']
            hits,_=trace(n,points[mask]-d[:2],front=True,highest=True)
            hull=np.maximum(hull,hits+d[2])
        assert np.allclose(hull,back,atol=.00001)
        for u in THRONE:
            n=nodes[u]
            delta=np.array(n['translation'])-skull['translation']
            z,_=trace(n,points[mask]-delta[:2],front=True,highest=True)
            assert not np.isfinite(z).any()
        clearance = throne_clearance(raw, nodes)
        checks.append(dict(throneClearance=clearance, path=path,uid=UID,mode=mode,stockPixels=int(mask.sum()),hullContacts=len(back),
                           throneProjectedPixels=0,sha256=sha256(raw).hexdigest()))
    model, = [m for m in models if m['referencePrototype']==target['prototype']]
    (out/(model['id']+'.glb')).write_bytes(bm.glb_bytes(model))
    (out/'review.json').write_text(json.dumps(dict(placements=checks),indent=2)+'\n')
    print(checks)

if __name__ == '__main__':
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    main(parser.parse_args().out)
