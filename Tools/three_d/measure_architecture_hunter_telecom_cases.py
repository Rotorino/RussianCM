"""Fit the three existing parent chassis as private comparison geometry in the Hunter server room."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
import scene
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(directory, fitted):
    directory.mkdir(parents=True, exist_ok=True)
    survey = json.loads((GENERATED/'architecture-hunter-telecom-survey.json').read_bytes())
    targets = survey['placements']
    path, = {t['path'] for t in targets}
    header, records = scene.read_map(bm.ROOT/path)
    neighbors = {n['uid'] for t in targets for n in t['neighbors']} | {t['uid'] for t in targets}
    refs = {records[u]['prototype'] for u in neighbors}
    sources = list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_walls.yml'))
    wanted = {m['id'] for _, entries in sources for m in entries if refs.intersection(m.get('sourcePrototypes', []))}
    models = bm.load_models(parsed_files=sources, scene_model_ids=wanted)
    if fitted:
        machines = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_telecom.yml')
        models.extend(machines)
        for machine in machines:
            (directory/(machine['id']+'.glb')).write_bytes(bm.glb_bytes(machine))
    else:
        parents = bm.load_models(bm.WORLD_SOURCE/'garrison_console_factory_cloud.yml',
                                 scene_model_ids={t['existingParentModel']['id'] for t in targets})
        for t in targets:
            parent, = [m for m in parents if m['id'] == t['existingParentModel']['id']]
            models.append(parent | {'sourcePrototypes': [t['prototype']]})
    records = {u: r for u, r in records.items() if u in neighbors or r['prototype'] in refs or
               {'Map', 'MapGrid'}.intersection(r['components'])}
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    data = scene.build_scene(header, records, catalog, models, furniture_defaults(refs, catalog))
    data['tiles'] = []
    data['instances'] = [e for e in data['instances'] if e['id'] in neighbors]
    if fitted:
        for e in data['instances']:
            if e['id'] in {t['uid'] for t in targets}:
                assert e.get('matchKind') == 'exact' and e.get('spriteState') in ('comm_server','broadcast_receiver','bus'), e
    data['map']['path'] = path
    results, hashes = [], {}
    for mode in ('region', 'whole'):
        family = 'fitted' if fitted else 'parent-chassis'
        f = directory/f'telecom-{family}-{mode}.glb'
        raw, _ = export_region(data, models, [0, 0, 0], 10000, False, False, whole_scene=mode == 'whole')
        f.write_bytes(raw)
        hashes[f.name] = sha256(raw).hexdigest()
        nodes, _ = placed_meshes(f)
        assert nodes.keys() == neighbors
        assert all(np.allclose(n.get('rotation', [0, 0, 0, 1]), [0, 0, 0, 1]) for n in nodes.values())
        solids = {u: exported_solids(raw, {u: n})[u] for u, n in nodes.items()}
        for t in targets:
            uid = t['uid']
            a = solids[uid]
            distances, intersections = {}, {}
            for n in t['neighbors']:
                peer = n['uid']
                b = solids[peer]
                span = np.minimum(a[:, None, 1], b[None, :, 1]) - np.maximum(a[:, None, 0], b[None, :, 0])
                intersections[peer] = int((span > 1e-6).all(axis=2).sum())
                distances[peer] = round(float(np.linalg.norm(np.maximum(-span, 0), axis=2).min()), 6)
            results.append(dict(mode=mode, uid=uid, model=nodes[uid]['extras']['modelId'],
                                bottom=round(float(a[:, 0, 1].min()), 6), top=round(float(a[:, 1, 1].max()), 6),
                                neighborClearance=distances, intersectingPairs=intersections))
    assert [r | {'mode': 'whole'} for r in results[:3]] == results[3:]
    filename = 'architecture-hunter-telecom-fit.json' if fitted else 'architecture-hunter-telecom-parent-fit.json'
    if fitted:
        assert all(r['bottom'] == 0 and not any(r['intersectingPairs'].values()) for r in results)
    (GENERATED/filename).write_text(json.dumps(dict(
        placements=results, exports=hashes, scope='Saved powered cases with neighboring hulls.' if fitted else 'Existing parent chassis with static frame-zero artwork, '
        'temporarily bound to the saved wrappers for measuring the hull clearance. Powered and maintenance '
        'appearance are outside this geometry comparison.'), indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--fitted', action='store_true')
    args = parser.parse_args()
    main(args.directory, args.fitted)
