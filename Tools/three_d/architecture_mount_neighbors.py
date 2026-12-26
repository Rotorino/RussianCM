"""Find saved wall-sign backings and co-located ladder fittings by their stock grid transforms."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

import inventory
from scene import finite_vector

ROOT = Path(__file__).resolve().parents[2]


def main(output,shops=False,shelves=False,targets_family=False,prefab_fittings=False,mohawk_intercoms=False,mohawk_seats=False,mohawk_controls=False):
    catalog = json.loads((ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    defs = {p['id']:p for p in catalog['prototypes']}
    refs = {p for p in defs if 'AU14WallFlagBase' in defs[p]['ancestors'] or
            p.startswith(('RMCOverheadBillboard','RMCOverheadRoadsign')) or 'CMUZLevelLadder' in defs[p]['components']}
    if shops:
        refs={p for p,row in defs.items() if {'AU14ShopkeeperVendorBase','AU14CashVendorBase','ArcadeBase'}.intersection(row['ancestors'])}
    elif shelves:
        refs={p for p,row in defs.items() if 'ShelfBase' in row['ancestors']}
    elif targets_family:
        refs={p for p,row in defs.items() if 'RMCTargetHuman' in [p,*row['ancestors']] or p=='TargetStrange'}
        refs.update(p for p,new in catalog['mapPrototypeMigrations'].items() if new in refs)
    elif prefab_fittings:
        refs={p for p,row in defs.items() if 'RMCPrefabGreebleBase' in row['ancestors']}
    elif mohawk_intercoms:
        refs={p for p,row in defs.items() if 'CMUMohawkIntercom' in row['ancestors']}
    elif mohawk_seats:
        refs={p for p,row in defs.items() if (row.get('sprite') or {}).get('sprite','').endswith('/omaha/seats.rsi')}
    elif mohawk_controls:
        refs={p for p,row in defs.items() if 'CMUMohawkControl' in row['ancestors']
              and any(isinstance(l,dict) and l.get('state') in ('ramp_control','doorctrl')
                      for l in (row.get('sprite') or {}).get('layers',[]))}
    all_neighbors = shops or targets_family or prefab_fittings or mohawk_intercoms or mohawk_seats or mohawk_controls
    rows = []
    for entry in {r['path']:r for r in catalog['maps']}.values():
        if not refs.intersection(entry['prototypeCounts']):
            continue
        path = ROOT/entry['path']
        cells = defaultdict(list)
        targets = []
        for group in re.split(rb'(?m)^- proto:[ \t]*',path.read_bytes())[1:]:
            name,_,body = group.partition(b'\n')
            ref = name.strip().decode().strip('"\'')
            if not ref:
                continue
            for e in re.split(rb'(?m)^  - uid: ',body)[1:]:
                uid = int(e.partition(b'\n')[0])
                transform = re.search(rb'(?m)^    - type: Transform\s*\r?\n((?:      [^\r\n]*\r?\n)*)',e)
                if not transform:
                    continue
                xf = dict(re.findall(rb'(?m)^      (parent|pos|rot): ([^\r\n]+)',transform[1]))
                if b'parent' not in xf:
                    continue
                grid = int(xf[b'parent'])
                x,y = finite_vector(xf.get(b'pos',b'0,0').decode())
                cell = (grid,int(x//1),int(y//1))
                cells[cell].append((ref,uid,x,y))
                if ref in refs:
                    detail = inventory.load_yaml(e.partition(b'\n')[2].decode())
                    c = {v['type']:v for v in (detail or {}).get('components',[])}
                    targets.append(dict(path=entry['path'],uid=uid,prototype=ref,pos=[x,y],grid=grid,
                                        yaw=xf.get(b'rot',b'0').decode(),sprite=c.get('Sprite')))
        for target in targets:
            x,y = target['pos']
            nearby = []
            for dx,dy in ((dx,dy) for dx in (-1,0,1) for dy in (-1,0,1) if all_neighbors or dx*dy==0):
                for p,uid,px,py in cells[target['grid'],int(x//1)+dx,int(y//1)+dy]:
                    if uid!=target['uid'] and (all_neighbors or dx==dy==0 or 'Wall' in p or 'Window' in p):
                        nearby.append((p,uid,px-x,py-y))
            target['neighbors'] = nearby
            rows.append(target)
    output.write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print(len(rows),'audited source positions')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--shops',action='store_true')
    parser.add_argument('--shelves',action='store_true')
    parser.add_argument('--targets',action='store_true')
    parser.add_argument('--prefab-fittings',action='store_true')
    parser.add_argument('--mohawk-intercoms',action='store_true')
    parser.add_argument('--mohawk-seats',action='store_true')
    parser.add_argument('--mohawk-controls',action='store_true')
    args=parser.parse_args()
    main(args.output,args.shops,args.shelves,args.targets,args.prefab_fittings,args.mohawk_intercoms,args.mohawk_seats,args.mohawk_controls)
