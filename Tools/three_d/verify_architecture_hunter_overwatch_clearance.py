"""Test the existing flat reactor assembly at the four main-deck table positions."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED, HULL
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out, reactor, upright):
    out.mkdir(exist_ok=True, parents=True)
    survey = json.loads((GENERATED/'architecture-hunter-overwatch-tables.json').read_bytes())
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites = {p['id']: p.get('sprite') for p in catalog['prototypes']}
    path = survey['path']
    header, records = scene.read_map(bm.ROOT/path)
    tables = {s['host'] for s in survey['placements']}
    walls = set(range(205202, 205210))
    consoles = {s['uid'] for s in survey['placements']} if upright else set()
    included = tables | walls | consoles
    refs = {records[uid]['prototype'] for uid in included}
    models = []
    files = ['colony_architecture_walls.yml', 'colony_architecture_hunter_tables.yml']
    if upright:
        files.append('colony_architecture_hunter_overwatch_tables.yml')
    for filename in files:
        docs = list(bm.model_files(bm.WORLD_SOURCE/filename))
        ids = {m['id'] for _, group in docs for m in group if refs.intersection(m.get('sourcePrototypes', []))}
        models.extend(bm.load_models(parsed_files=docs, scene_model_ids=ids))
    snap = {uid:r for uid,r in records.items() if uid in included or r['prototype'].startswith(HULL)
            or {'Map','MapGrid'}.intersection(r['components'])}
    data = scene.build_scene(header, snap, catalog, models, furniture_defaults(refs, catalog))
    data['map']['path'] = path
    data['tiles'] = []
    data['instances'] = [v for v in data['instances'] if v['id'] in included]
    assert {v['id'] for v in data['instances']} == included
    rows = []
    hashes = {}
    for mode in ('region', 'whole'):
        if not upright:
            source = reactor/f'saved-{mode}.glb'
            src_nodes, _ = placed_meshes(source)
            src = src_nodes[103438]
            assert src['extras']['modelId']=='CMU3DHunterReactorDesk'
            local = exported_solids(source.read_bytes(), {103438:src})[103438] - src['translation']
            hashes['reactor-'+source.name] = sha256(source.read_bytes()).hexdigest()
        raw, _ = export_region(data, models, [0,0,0], 10000, False, False, whole_scene=mode=='whole')
        family = 'upright-consoles' if upright else 'console-table-hulls'
        file = out/f'{family}-{mode}.glb'
        file.write_bytes(raw)
        hashes[file.name] = sha256(raw).hexdigest()
        nodes, trace = placed_meshes(file)
        assert set(nodes)==included
        boxes = exported_solids(raw, nodes)
        for s in survey['placements']:
            uid = s['uid']
            x,y = scene.finite_vector(records[uid]['components']['Transform']['pos'])
            dx,dy = scene.finite_vector(sprites[s['prototype']]['offset'])
            table_top = boxes[s['host']][:,1,1].max()
            if upright:
                node = nodes[uid]
                origin = np.array(node['translation'])
                assert np.allclose(origin,[x+round(dx*32)/32,table_top+.002,-y-round(dy*32)/32],atol=1e-5,rtol=0), (uid,origin)
                candidate = boxes[uid]
                yy, xx = np.indices((32,32))
                rays = np.c_[((xx-15.5)/32).ravel(),((yy-15.5)/32).ravel()]
                foot,_ = trace(node,rays,lowest=True)
                host = nodes[s['host']]
                delta = origin-np.array(host['translation'])
                top,_ = trace(host,rays+delta[[0,2]],highest=True)
                bearing = np.isclose(foot,0,atol=1e-6)
                assert bearing.any() and np.allclose((delta[1]+foot-top)[bearing],.002,atol=1e-6)
            else:
                candidate = local + [x+round(dx*32)/32,table_top+.002,-y-round(dy*32)/32]
            collisions = {}
            for wall in sorted(included-{uid} if upright else walls):
                other = boxes[wall]
                spans = np.minimum(candidate[:,None,1],other[None,:,1])-np.maximum(candidate[:,None,0],other[None,:,0])
                hit = (spans>1e-6).all(axis=2)
                if hit.any():
                    collisions[wall] = int(hit.sum())
            row = dict(mode=mode, uid=uid, tableTop=round(float(table_top),6))
            if upright:
                row.update(footSamples=int(bearing.sum()), intersectingNeighborCuboids=collisions)
            else:
                row['intersectingWallCuboids']=collisions
            rows.append(row)
    assert [r|{'mode':'whole'} for r in rows[:4]] == rows[4:]
    report = dict(path=path, placements=rows, hashes=hashes,
                  scope='Rigid translation of the previously reviewed reactor model above each saved tabletop. Cuboid pairs indicate positive solid intersection. The stock console and its live interaction are unmodified.')
    name = 'architecture-hunter-overwatch-clearance.json'
    if upright:
        name='architecture-hunter-overwatch-upright.json'
        report['scope']='Private saved assembly, four upright control cases with four table ends and eight flanking and rear hull cells. Foot samples check the tabletop and cuboid pairs report positive solid intersection.'
    (GENERATED/name).write_text(json.dumps(report,indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('reactor', type=Path)
    parser.add_argument('--upright', action='store_true')
    args = parser.parse_args()
    main(args.out, args.reactor, args.upright)
