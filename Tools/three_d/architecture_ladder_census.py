"""Read every saved traversal ladder, including link IDs and per-instance source overrides."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from inventory import load_yaml

ROOT = Path(__file__).resolve().parents[2]


def collect(inventory):
    owners = {'Ladder','CMUZLevelLadder','CMUDeployableZLevelLadder'}
    refs = {r['id'] for r in inventory['prototypes'] if owners.intersection(r['components'])}
    rows = []
    for entry in inventory['maps']:
        if not refs.intersection(entry['prototypeCounts']):
            continue
        path = ROOT/entry['path']
        for group in re.split(rb'(?m)^- proto:[ \t]*',path.read_bytes())[1:]:
            name,_,body = group.partition(b'\n')
            ref = name.strip().decode().strip('"\'')
            if ref not in refs:
                continue
            for entity in load_yaml(body.decode())['entities']:
                rows.append(dict(path=entry['path'],prototype=ref,uid=entity['uid'],
                    components={c['type']:{k:v for k,v in c.items() if k!='type'} for c in entity.get('components',[])},
                    missing=entity.get('missingComponents',[])))
    expected = Counter()
    for entry in inventory['maps']:
        expected.update({r:n for r,n in entry['prototypeCounts'].items() if r in refs})
    assert Counter(row['prototype'] for row in rows)==expected
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    rows = collect(json.loads((ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes()))
    args.output.write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print(len(rows),'saved ladders in',len({r['path'] for r in rows}),'files')
    for ref in sorted({r['prototype'] for r in rows}):
        placed = [r['components'] for r in rows if r['prototype']==ref]
        print(ref,len(placed),Counter(str(c.get('Sprite')) for c in placed),Counter(tuple(sorted(c)) for c in placed))
