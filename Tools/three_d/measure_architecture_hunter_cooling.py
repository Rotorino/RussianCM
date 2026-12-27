"""Locate the saved gas coolers and their exposed port, trim and machinery neighbors."""
from collections import defaultdict
import json

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from verify_architecture_hunter_table_terminals import furniture_defaults


def survey(catalog, refs):
    rows = []
    for path in sorted({r['path'] for r in catalog['maps'] if refs.intersection(r['prototypeCounts'])}):
        _, records = scene.read_map(bm.ROOT/path)
        by_grid = defaultdict(list)
        for uid, rec in records.items():
            t = rec['components'].get('Transform', {})
            if 'parent' in t:
                x, y = scene.finite_vector(t.get('pos','0,0'))
                by_grid[t['parent']].append((uid,rec['prototype'],x,y))
        for grid, entities in by_grid.items():
            for uid, ref, x, y in entities:
                if ref not in refs:
                    continue
                peers = [dict(uid=other,prototype=proto,delta=[px-x,py-y])
                         for other,proto,px,py in entities if other!=uid and abs(px-x)<=1 and abs(py-y)<=1]
                rows.append(dict(path=path,uid=uid,prototype=ref,grid=grid,position=[x,y],neighbors=peers))
    return rows


def main():
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    refs = {p['id'] for p in catalog['prototypes']
            if p['id'].startswith('CMUHunterShipPlacedGasThermoMachineFreezerFreezer0')}
    assert len(refs)==2
    rows = survey(catalog,refs)
    assert len(rows)==3
    resolved = furniture_defaults(refs,catalog)
    sources = {p:{k:v for k,v in c.items() if k in ('Sprite','SubFloorHide','Fixtures','GasThermoMachine','GenericVisualizer','RemoveComponents')}
               for p,c in resolved.items()}
    (GENERATED/'architecture-hunter-cooling.json').write_text(
        json.dumps(dict(placements=rows,sources=sources),indent=2)+'\n', encoding='utf-8')


if __name__=='__main__':
    main()
