"""Replay the two saved table families against their original RSI and local map neighbors."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

import numpy as np

import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from author_skyblue_carpet import QUADRANTS, RECTS
from export_scene import export_region
from layout import corner_parts, corner_states
from placement import surfaces
from planet_placed_glb_check import placed_meshes


def verify_corners(model, source):
    art = {}
    @lru_cache(maxsize=32)
    def source_crop(state, direction):
        return source.frame(model['referenceRsi'], f'state_{state}', direction).crop(RECTS[direction])

    for mask in range(256):
        parts = corner_parts(model, mask)
        image = np.zeros((32, 32, 4), dtype=np.uint8)
        support = np.zeros((32, 32), dtype=bool)
        for part, state, quarter in zip(parts, corner_states(mask), QUADRANTS):
            direction = quarter[-1]
            l, t, r, b = RECTS[direction]
            crop = source_crop(state, direction)
            assert np.array_equal(crop, bm.surfaces.load_surfaces()[part['surface']]['image'])
            image[t:b,l:r] = crop
            support[t:b,l:r] = np.asarray(crop)[:,:,3] >= 128
            if direction in (0,3) and not state & (4 if direction == 0 else 1):
                support[24:,l:r] = False
        observed = np.zeros_like(support)
        for (l,b,_), (r,t,z) in surfaces({**model, 'parts': parts}):
            assert z == .86
            observed[int(16-32*t):int(16-32*b),int(16+32*l):int(16+32*r)] = True
        assert support.any() and np.array_equal(support, observed), (model['id'],mask)
        art[mask] = image
    return art


def cell(record):
    transform = record['components'].get('Transform', {})
    x, y = scene.finite_vector(transform.get('pos', '0,0'))
    return transform.get('parent'), math.floor(x), math.floor(y)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--stock',action='store_true')
    args = parser.parse_args()
    family = 'stock_tables' if args.stock else 'map_tables'
    args.output.mkdir(parents=True, exist_ok=True)
    models = bm.load_models(bm.WORLD_SOURCE / ('colony_architecture_'+family+'.yml'))
    by_ref = {m['referencePrototype']: m for m in models}
    source = Sources()
    art = {ref: verify_corners(m,source) for ref,m in by_ref.items()}
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {}
    counts = Counter()
    masks = Counter()
    samples = np.array([((x-15.5)/32,(y-15.5)/32) for y in range(32) for x in range(32)])
    manifest = json.loads((bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/manifest.json').read_bytes())
    bindings = {ref:m['id'] for m in manifest['models'] for ref in m['sourcePrototypes']}
    files = list(bm.model_files(bm.WORLD_SOURCE))
    props = {r['id']:r for _,rows in files for r in rows if r.get('placement') == 'surface'}
    attached = 0
    for entry in inv['maps']:
        if not by_ref.keys() & entry['prototypeCounts'].keys():
            continue
        path = bm.ROOT/entry['path']
        header, records = scene.read_map(path, inv.get('mapPrototypeMigrations'))
        targets = {k for k,r in records.items() if r['prototype'] in by_ref}
        nearby = {(p,x+dx,y+dy) for p,x,y in map(cell,(records[k] for k in targets))
                  for dx in (-1,0,1) for dy in (-1,0,1)}
        local = {k for k,r in records.items() if cell(r) in nearby}
        for uid in list(local):
            parent = records[uid]['components'].get('Transform',{}).get('parent')
            while parent in records and parent not in local:
                local.add(parent)
                parent = records[parent]['components'].get('Transform',{}).get('parent')
        subset = {k:records[k] for k in local}
        for rec in subset.values():
            if 'MapGrid' in rec['components']:
                rec['components']['MapGrid']['chunks'] = {}
        refs = {r['prototype'] for r in subset.values() if r['prototype']}
        for ref in refs-defaults.keys():
            defaults[ref] = inventory.component_map(resolver.resolve(ref))
        ids = {bindings.get(ref) for ref in refs} & props.keys()
        lib = models + bm.load_models(parsed_files=files,scene_model_ids=ids)
        catalog = {**inv,'prototypes':[r for r in inv['prototypes'] if r['id'] in refs]}
        sc = scene.build_scene(header,subset,catalog,lib,defaults)
        sc['map']['path'] = str(path)
        sc['instances'] = [e for e in sc['instances'] if e['id'] in targets or
                           (e.get('support') or {}).get('entity') in targets]
        sc['tiles'] = []
        entities = {e['id']:e for e in sc['instances']}
        assert targets <= entities.keys()
        neighbors = defaultdict(set)
        for rec in subset.values():
            components = defaults.get(rec['prototype'], {})
            smooth = {**components.get('IconSmooth',{}), **rec['components'].get('IconSmooth',{})}
            transform = {**components.get('Transform',{}), **rec['components'].get('Transform',{})}
            if smooth.get('enabled',True) and transform.get('anchored') and smooth.get('key'):
                neighbors[cell(rec)].add(smooth['key'])
        for uid in targets:
            e = entities[uid]
            p,x,y = cell(records[uid])
            smooth = defaults[e['prototype']]['IconSmooth']
            keys = {smooth['key'],*smooth.get('additionalKeys',[])}
            directions = [(0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,-1),(-1,1)]
            mask = sum(1<<bit for bit,(dx,dy) in enumerate(directions) if keys & neighbors[p,x+dx,y+dy])
            assert e['connectionMask'] == mask, (path,uid,mask,e)
            assert e['matchKind']=='exact' and abs(e['renderYaw'])<1e-6
            counts[e['prototype']] += 1
            masks[e['prototype'],e['connectionMask']] += 1
        attached += len(entities)-len(targets)
        for whole in (False,True):
            raw,_ = export_region(sc,lib,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            file = args.output / (path.parent.name+'-'+path.stem+('-whole' if whole else '-region')+'.glb')
            file.write_bytes(raw)
            doc = json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
            roots,trace = placed_meshes(file)
            assert entities.keys() <= roots.keys()
            for uid,e in entities.items():
                x,y,z = e['position']
                ox,oy,oz = e.get('renderOffset',[0,0,0])
                root = roots[uid]
                assert math.dist(root['translation'],[x+ox,z+oz,-y-oy]) < 1e-5
                if uid not in targets:
                    assert abs(e['support']['height']-.86)<1e-6
                    continue
                expected = art[e['prototype']][e['connectionMask']].reshape(-1,4)
                heights, pixels = trace(root,samples)
                top = np.isclose(heights,.86)
                visible = expected[:,3]>0
                assert np.array_equal(top,visible) and np.array_equal(pixels[top],expected[top]), (path,uid)
                tint = bm.rgba(by_ref[e['prototype']]['referenceTint'])
                factor = [bm.linear(c) for c in tint[:3]] + [tint[3]]
                stack = [root]
                while stack:
                    node = stack.pop()
                    stack.extend(doc['nodes'][i] for i in node.get('children',[]))
                    for prim in doc['meshes'][node['mesh']]['primitives'] if 'mesh' in node else []:
                        paint = doc['materials'][prim['material']]['pbrMetallicRoughness']
                        assert np.allclose(paint['baseColorFactor'],factor), (path,uid,paint)
        print(path.name,len(targets),'tables,',len(entities)-len(targets),'supported items',flush=True)
    expected_counts = (Counter(Table=19,TableCarpet=13,TableFancyBlack=4,TableFancyPink=4,TableFancyWhite=1,
                               TableWood=6,TableGlass=3,TableCounterWood=3) if args.stock else
                       Counter(RMCTablePrisonBrown=36,TableCounterMetal=31))
    assert counts == expected_counts, counts
    raw_models = {m['id']+'.glb':bm.glb_bytes(m) for m in models}
    hashes = json.dumps({k:sha256(v).hexdigest() for k,v in raw_models.items()},sort_keys=True,indent=2)
    folder = args.output.parent / (family+'-'+sha256(hashes.encode()).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    for name,data in [*raw_models.items(),('snapshot.json',hashes.encode())]:
        file = folder/name
        if file.exists():
            assert file.read_bytes()==data
        else:
            file.write_bytes(data)
    print(folder,counts,attached,'supported items',sorted(masks.items()))


if __name__ == '__main__':
    main()
