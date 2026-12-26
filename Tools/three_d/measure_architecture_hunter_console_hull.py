"""Probe saved Hunter hull faces at a common reference elevation for console fitting."""
import json

import numpy as np

import build_models as bm
import inventory
import scene
from architecture_hunter_gallery_inventory import GENERATED, HULL
from export_scene import export_region
from measure_architecture_hunter_gallery import CENTER
from planet_placed_glb_check import placed_meshes


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    inventory_data = json.loads((GENERATED / 'all-maps/inventory.json').read_bytes())
    evidence = json.loads((GENERATED / 'architecture-hunter-console-ensembles.json').read_bytes())
    placements = [r for r in evidence['placements'] if r['context'].startswith('Hull')]
    files = list(bm.model_files(bm.WORLD_SOURCE / 'colony_architecture_walls.yml'))
    host_refs = {n['prototype'] for r in placements for n in r['neighbors']['paintedCenter'] + r['neighbors']['boundaryHull']
                 if n['prototype'].startswith(HULL)}
    models = bm.load_models(parsed_files=files, scene_model_ids={
        m['id'] for _, group in files for m in group if host_refs.intersection(m.get('sourcePrototypes', []))})
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    defs = {ref: inventory.component_map(resolver.resolve(ref)) for ref in host_refs}
    results = []
    for path in sorted({r['path'] for r in placements}):
        header, records = scene.read_map(bm.ROOT / path)
        rows = [r for r in placements if r['path'] == path]
        host_uids = {n['uid'] for r in rows for n in r['neighbors']['paintedCenter'] + r['neighbors']['boundaryHull']
                     if n['prototype'].startswith(HULL)}
        # Include the adjoining walls when computing the wall's model variant.
        rec = {u: r for u, r in records.items() if r['prototype'].startswith(HULL)
               or 'Map' in r['components'] or 'MapGrid' in r['components']}
        data = scene.build_scene(header, rec, inventory_data, models, defs)
        data['tiles'] = []
        data['map']['path'] = path
        data['instances'] = [e for e in data['instances'] if e['id'] in host_uids]
        for mode in ('region', 'whole'):
            raw, _ = export_region(data, models, [0, 0, 0], 10000, False, False, all_levels=True, whole_scene=mode == 'whole')
            dest = out / (path.split('/')[-1].removesuffix('.yml') + '-' + mode + '.glb')
            dest.write_bytes(raw)
            nodes, trace = placed_meshes(dest)
            assert set(nodes) == host_uids
            for r in rows:
                dx, dy = r['spriteOffset']
                cx, cy = np.add(r['position'], r['spriteOffset'])
                side = abs(dx) > abs(dy)
                # An eastward shift from the room reaches the west face (low glTF X).
                # A northward shift reaches the south face (high glTF Z).
                low = dx > 0 if side else dy < 0
                candidates = []
                for host in r['neighbors']['paintedCenter'] + r['neighbors']['boundaryHull']:
                    if not host['prototype'].startswith(HULL):
                        continue
                    node = nodes[host['uid']]
                    px, z, py = node['translation']
                    tangent = -cy - py if side else cx - px
                    points = np.array([[tangent + i / 32, CENTER - z] for i in (-2, -1, 0, 1, 2)])
                    hit, _ = trace(node, points, side=side, front=not side, lowest=low, highest=not low)
                    if np.isfinite(hit).any():
                        coordinates = [round(float(value + (px if side else py)), 6) if np.isfinite(value) else None for value in hit]
                        candidates.append(dict(uid=host['uid'], coordinates=coordinates))
                results.append(dict(path=path, uid=r['uid'], mode=mode, axis='gltfX' if side else 'gltfZ',
                                    elevation=CENTER, hits=candidates))
    normalized = lambda mode: [r | {'mode': ''} for r in results if r['mode'] == mode]
    assert normalized('region') == normalized('whole')
    (out / 'review.json').write_text(json.dumps(results, indent=2) + '\n')
    print(len(placements), 'placements;', sum(any(h['coordinates'][2] is not None for h in r['hits']) for r in normalized('region')), 'center rays reached hull')
