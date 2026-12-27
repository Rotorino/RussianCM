"""Measure the Hunter mortuary floor under the saved case and extended tray artwork."""
import argparse
from collections import Counter
from itertools import groupby
import json
import struct
from pathlib import Path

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
    rows = json.loads((GENERATED / 'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    path, = {r['path'] for r in rows}
    header, records = scene.read_map(bm.ROOT / path)
    catalog = json.loads((GENERATED / 'all-maps/inventory.json').read_bytes())
    refs = {r['id']: r for r in catalog['prototypes']}
    centers = np.array([r['position'] for r in rows])
    files = list(bm.model_files(bm.WORLD_SOURCE / 'colony_architecture_hunter_deck.yml'))
    deck_refs = {ref for _, group in files for m in group for ref in m.get('sourcePrototypes', [])}
    deck = {}
    for uid, r in records.items():
        if r['prototype'] not in deck_refs:
            continue
        xy = scene.finite_vector(r['components']['Transform']['pos'])
        if (np.max(np.abs(centers - xy), axis=1) <= 2.5).any():
            deck[uid] = r
    owners = {r['prototype'] for r in deck.values()}
    models = bm.load_models(parsed_files=files, scene_model_ids={
        m['id'] for _, group in files for m in group if owners.intersection(m.get('sourcePrototypes', []))})
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    defs = {ref: inventory.component_map(resolver.resolve(ref)) for ref in owners}
    selected = {u: r for u, r in records.items() if u in deck or 'Map' in r['components'] or 'MapGrid' in r['components']}
    data = scene.build_scene(header, selected, catalog, models, defs)
    data['map']['path'] = path
    data['instances'] = [e for e in data['instances'] if e['id'] in deck]
    lo = np.floor(centers.min(axis=0)).astype(int) - 2
    hi = np.floor(centers.max(axis=0)).astype(int) + 2
    data['tiles'] = [t for t in data['tiles'] if lo[0] <= t['x'] <= hi[0] and lo[1] <= t['y'] <= hi[1]]
    assert data['tiles']
    for mode in ('region', 'whole'):
        raw, _ = export_region(data, models, [0, 0, 0], 10000, False, True, all_levels=True, whole_scene=mode == 'whole')
        dest = out / (mode + '.glb')
        dest.write_bytes(raw)
        assert set(placed_meshes(dest)[0]) == set(deck)
    sample_exports(out, rows)


def sample_exports(out, rows):
    checks = []
    art = Sources()
    for mode in ('region','whole'):
        dest = out / (mode + '.glb')
        nodes, trace = placed_meshes(dest)
        raw = dest.read_bytes()
        size, = struct.unpack_from('<I', raw, 12)
        doc = json.loads(raw[20:20+size])
        terrain = [n for n in doc['nodes'] if n.get('name', '').startswith('Tile ') and 'translation' in n]
        assert terrain
        supports = list(nodes.items()) + [(0, n) for n in terrain]
        for r in rows:
            x, y = r['position']
            dx, dy = scene.finite_vector(r['offset'])
            for state in ('sarcophagus1', 'sarcophagus0', 'sarcomat'):
                first = art.frame('CMU14/Yautja/Structures/sarcophagus.rsi', state)
                meta = next(s for s in art.metadata['CMU14/Yautja/Structures/sarcophagus.rsi']['states'] if s['name'] == state)
                index = int(r['direction'] == 'North' and meta.get('directions', 1) > 1)
                frame = art.frame('CMU14/Yautja/Structures/sarcophagus.rsi', state, index) if index else first
                tx, ty = scene.finite_vector(r['trayLayer']['offset']) if state == 'sarcomat' else (0, 0)
                yy, xx = np.where(np.asarray(frame)[:, :, 3] > 0)
                pts = np.c_[x+dx+tx+(xx-(frame.width-1)/2)/32, -y-dy-ty+(yy-(frame.height-1)/2)/32]
                top = np.full(len(pts), -np.inf)
                hosts = np.zeros(len(pts), dtype=int)
                for uid, n in supports:
                    px, z, py = n['translation']
                    if abs(px-x-tx)>2 or abs(py+y+ty)>2:
                        continue
                    h, _ = trace(n, pts-[px,py], highest=True)
                    above = h+z > top
                    hosts[above] = uid
                    top[above] = h[above]+z
                assert np.isfinite(top).all(), (r['uid'], state)
                packed = np.rint(top*1000000).astype(int).tolist()
                checks.append(dict(uid=r['uid'], state=state, mode=mode, pixels=len(packed),
                                   minimum=min(packed)/1e6, maximum=max(packed)/1e6,
                                   highestContacts=packed.count(max(packed)), hosts=Counter(hosts.tolist()),
                                   microunitRuns=[(a,len(list(b))) for a,b in groupby(packed)]))
    half = len(checks)//2
    assert [r | {'mode':''} for r in checks[:half]] == [r | {'mode':''} for r in checks[half:]]
    (out/'review.json').write_text(json.dumps(dict(path=rows[0]['path'], checks=checks, notes=[
        'Each run covers consecutive opaque pixels in row-major source order. Host zero denotes exported grid tiles.'
    ]), indent=2)+'\n')
    print(len(checks), 'placement/state/export cases;', sorted({(r['state'],r['minimum'],r['maximum']) for r in checks}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--sample-exports',action='store_true')
    args=p.parse_args()
    if args.sample_exports:
        rows=json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
        sample_exports(args.out,rows)
    else:
        main(args.out)
