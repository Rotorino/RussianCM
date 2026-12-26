"""Measure the saved Hunter end tables under two supply terminals in both scene exports."""
import json

import numpy as np

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    evidence = json.loads((GENERATED / 'architecture-hunter-console-ensembles.json').read_bytes())
    terminals = [r for r in evidence['placements'] if r['context'].startswith('Reinforced end table')]
    paths = {r['path'] for r in terminals}
    assert len(paths) == 1 and len(terminals) == 2
    path = paths.pop()
    header, records = scene.read_map(bm.ROOT / path)
    models = bm.load_models(bm.WORLD_SOURCE / 'colony_architecture_hunter_tables.yml')
    catalog = json.loads((GENERATED / 'all-maps/inventory.json').read_bytes())
    tables = {n['uid'] for r in terminals for n in r['neighbors']['paintedCenter']
              if '1tileendtable' in n['prototype']}
    hosts = {u: r for u, r in records.items() if u in tables or 'Map' in r['components'] or 'MapGrid' in r['components']}
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    defs = {records[u]['prototype']: inventory.component_map(resolver.resolve(records[u]['prototype'])) for u in tables}
    data = scene.build_scene(header, hosts, catalog, models, defs)
    data['tiles'] = []
    data['map']['path'] = path
    data['instances'] = [e for e in data['instances'] if e['id'] in tables]
    refs = {r['id']: r for r in catalog['prototypes']}
    art = Sources()
    results = []
    for mode in ('region', 'whole'):
        raw, _ = export_region(data, models, [0, 0, 0], 10000, False, False, all_levels=True, whole_scene=mode == 'whole')
        dest = out / f'end-tables-{mode}.glb'
        dest.write_bytes(raw)
        nodes, trace = placed_meshes(dest)
        assert set(nodes) == tables
        for r in terminals:
            sprite = refs[r['prototype']]['sprite']
            state = r['visibleLayers'][0]['state']
            direction = {'South': 0, 'North': 1, 'East': 2, 'West': 3}.get(sprite.get('overrideDir'), 0)
            paint = np.asarray(art.frame(sprite['sprite'], state, direction))
            ys, xs = np.where(paint[:, :, 3] > 0)
            x, y = np.add(r['position'], r['spriteOffset'])
            points = np.c_[x + (xs - (paint.shape[1] - 1) / 2) / 32, -y + (ys - (paint.shape[0] - 1) / 2) / 32]
            host, = [n['uid'] for n in r['neighbors']['paintedCenter'] if n['uid'] in tables]
            px, z, py = nodes[host]['translation']
            top, _ = trace(nodes[host], points - [px, py], highest=True)
            finite = top[np.isfinite(top)] + z
            results.append(dict(path=path, uid=r['uid'], table=host, mode=mode, pixels=len(xs),
                                supported=len(finite), heights=np.unique(finite.round(5)).tolist()))
    assert [r | {'mode': ''} for r in results[:2]] == [r | {'mode': ''} for r in results[2:]]
    (out / 'review.json').write_text(json.dumps(results, indent=2) + '\n')
    print(results)
