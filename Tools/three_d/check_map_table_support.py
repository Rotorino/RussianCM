"""Compare table support rectangles with the selected source artwork for all masks."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from author_map_colony_tables import MODEL
from author_skyblue_carpet import RECTS, QUADRANTS
from layout import corner_parts
from placement import resolve_placements, surfaces


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reported', type=Path, help='Optional independent table-support.json')
    args = parser.parse_args()
    rows = yaml.load(MODEL.read_bytes(), Loader=yaml.CSafeLoader)
    art_source = bm.WORLD_SOURCE / 'cmu_map_colonytables_surfaces.yml'
    images = {s['id']: np.asarray(Image.open(bm.resource_file(s['texture'])).convert('RGBA'))[:,:,3] >= 128
              for s in yaml.safe_load(art_source.read_bytes())}
    bounds = {}
    opaque = gaps = 0
    for model in rows:
        for mask in range(256):
            parts = corner_parts(model, mask)
            expected = np.zeros((32,32), dtype=bool)
            supported = expected.copy()
            rects = []
            for part, quarter in zip(parts, QUADRANTS):
                left, top, right, bottom = RECTS[quarter[-1]]
                surface = part['surface']
                expected[top:bottom,left:right] = images[surface]
            for (x0,y0,_), (x1,y1,height) in surfaces({**model, 'parts':parts}):
                assert height == .86
                rects.append((x0,y0,x1,y1))
                supported[int(16-y1*32):int(16-y0*32),int(16+x0*32):int(16+x1*32)] = True
            assert np.array_equal(supported, expected), (model['id'],mask)
            bounds[model['sourcePrototypes'][0], mask] = rects
            opaque += int(expected.sum())
            gaps += int((~expected).sum())
    print(f'{len(bounds)} masks, {opaque} opaque pixels supported, {gaps} transparent pixels excluded')
    if args.reported:
        reports = json.loads(args.reported.read_bytes())
        refs = {r[1] for r in reports}
        props = {}
        for path in bm.WORLD_SOURCE.glob('*.yml'):
            data = path.read_bytes()
            if not any(ref.encode() in data for ref in refs):
                continue
            for row in yaml.load(data, Loader=yaml.CSafeLoader):
                for ref in refs.intersection(row.get('sourcePrototypes', [])):
                    props[ref] = row
        for path, item, uid, table, table_uid, u, v, known_mask in reports:
            assert all(any(x0 <= u <= x1 and y0 <= v <= y1 for x0,y0,x1,y1 in bounds[table,mask])
                       for mask in range(256) if mask & known_mask == known_mask), (path, item, uid, table_uid)
            top = next(m for m in rows if table in m['sourcePrototypes'])
            prop = props[item]
            instances = [dict(id=table_uid,modelId=top['id'],geometryKey='table',position=[0,0,0],yaw=0,matchKind='exact'),
                         dict(id=uid,modelId=prop['id'],position=[u,v,0],yaw=0,matchKind='exact')]
            resolve_placements(instances,[top,prop],{'table':corner_parts(top,known_mask)})
            support = instances[1]['support']
            assert (support['entity'],support['height']) == (table_uid,.86), (path,uid,support)
        print(f'{len(reports)} reported placements supported under every compatible neighbor mask')


if __name__ == '__main__':
    main()
