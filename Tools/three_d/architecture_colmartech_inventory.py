"""Enumerate stage 55 banks and their immediate neighbors from each actual save."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from architecture_hunter_gallery_inventory import GENERATED
import build_models as bm
import scene


def survey(sprite_filter,total,filename,selected=None):
    queued=json.loads((GENERATED/'architecture-ship-assembly-queue.json').read_bytes())
    inventory=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    banks={p['id']:p['sprite']['sprite'] for p in inventory['prototypes']
           if sprite_filter in ((p.get('sprite') or {}).get('sprite') or '')}
    ship_refs={ref for group in queued['placements'].values() for path,_,ref in group
               if {'Ships','Dropships','Shuttles','Vehicles'}.intersection(Path(path).parts)}
    banks={ref:sprite for ref,sprite in banks.items() if ref in ship_refs and (selected is None or ref in selected)}
    saves=defaultdict(dict)
    for group in queued['placements'].values():
        for path,u,ref in group:
            if ref in banks:
                saves[path][u]=ref
    migrations=inventory['mapPrototypeMigrations']
    rows=[]
    hashes={}
    for path,units in saves.items():
        hashes[path]=sha256((bm.ROOT/path).read_bytes()).hexdigest()
        _,records=scene.read_map(bm.ROOT/path,migrations)
        transforms=scene.WorldTransforms(records)
        cells=defaultdict(list)
        for uid,record in records.items():
            tr=record['components'].get('Transform',{})
            if 'parent' not in tr:
                continue
            x,y=scene.finite_vector(tr.get('pos','0,0'))
            cells[tr['parent'],int(x),int(y)].append((uid,x,y))
        for u,ref in units.items():
            assert records[u]['prototype']==ref,(path,u,ref,records[u]['prototype'])
            components=records[u]['components']
            tr=components['Transform']
            x,y=scene.finite_vector(tr['pos'])
            neighbors=[]
            for i in range(int(x)-2,int(x)+3):
                for j in range(int(y)-2,int(y)+3):
                    for uid,px,py in cells[tr['parent'],i,j]:
                        if uid!=u and max(abs(px-x),abs(py-y))<=1.25:
                            neighbors.append(dict(uid=uid,prototype=records[uid]['prototype'],delta=[px-x,py-y]))
            rows.append(dict(path=path,uid=u,prototype=ref,savedPrototype=records[u].get("savedPrototype",ref),sprite=banks[ref],world=transforms.resolve(u)[:3],components=components,neighbors=neighbors))
    assert len(rows)==total,(len(rows),len(saves))
    (GENERATED/filename).write_text(
        json.dumps(dict(sources=hashes,placements=rows),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    survey('/ColMarTech/',190,'architecture-colmartech-inventory.json')
