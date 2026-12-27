"""Check saved stair eligibility for the native height-curve mesh."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from inventory import Resolver, component_map, load_prototypes, load_yaml
from multiz import stair_parts

ROOT = Path(__file__).resolve().parents[2]


def main(report):
    rows = json.loads(report.read_text(encoding='utf-8'))['entities']
    stairs = {row['prototype']:row for row in rows if row['family']=='stairs'}
    kinds, _, _ = load_prototypes(ROOT,include_art=False)
    resolver = Resolver(kinds['entity'])
    covered, residual = Counter(), Counter()
    for path in (ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        data = path.read_bytes()
        grid_list = re.search(rb'(?m)^grids:\s*\r?\n((?:- \d+\r?\n)+)',data)
        grids = set(map(int,re.findall(rb'\d+',grid_list[1]))) if grid_list else set()
        groups = re.split(rb'(?m)^- proto:[ \t]*', data)
        nonunit = set()
        for group in groups[1:]:
            if b'tileSize:' not in group:
                continue
            for record in re.split(rb'(?m)^  - uid: ', group)[1:]:
                uid = int(record.splitlines()[0])
                if uid in grids and any(float(size)!=1 for size in re.findall(rb'(?m)^      tileSize: (\d+(?:\.\d+)?)',record)):
                    nonunit.add(uid)
        for group in groups[1:]:
            raw, _, body = group.partition(b'\n')
            key = raw.strip().decode().strip('"\'')
            if key not in stairs or stairs[key]['model']:
                continue
            comps = component_map(resolver.resolve(stairs[key].get('resolvedPrototype',key)))
            for entity in load_yaml(body.decode())['entities']:
                c = {x['type']:x for x in entity.get('components',[])}
                ground = {**comps.get('CMUZLevelHighGround',{}),**c.get('CMUZLevelHighGround',{})}
                xf = {**comps.get('Transform',{}),**c.get('Transform',{})}
                curve = ground.get('heightCurve',[1.05,1.05])
                if (ground.get('stick') and not ground.get('supportOnlyFromAbove') and len(curve)>=2
                        and max(curve)-min(curve)>.01 and xf.get('anchored') and xf.get('parent') in grids-nonunit
                        and 'CMUZLevelHighGround' not in entity.get('missingComponents',[])):
                    parts = stair_parts(curve, 0, ground.get('corner',False))
                    assert parts
                    covered[key] += 1
                else:
                    residual[key] += 1
                    if key.startswith('CMUMultiZStairs'):
                        print(path.name, key, entity['uid'], 'parent', xf.get('parent'), 'anchored', xf.get('anchored'),
                              'unit grid', xf.get('parent') in grids-nonunit, 'curve',curve,
                              'stick',ground.get('stick'), 'supportOnlyFromAbove',ground.get('supportOnlyFromAbove'))
    assert sum(covered.values())+sum(residual.values()) == sum(r['placements'] for r in stairs.values() if not r['model'])
    print('Native stair placements:',sum(covered.values()), dict(covered))
    print('Remaining stairs:',sum(residual.values()),dict(residual))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    main(parser.parse_args().report)
