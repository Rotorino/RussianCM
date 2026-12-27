"""Locate the fixed three-table console banks and their saved controls in both shuttles."""
from collections import defaultdict
import json
from math import floor

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources


def main():
    inventory=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={r['id']:r.get('sprite') for r in inventory['prototypes']}
    base='CMUYautjaHunterShuttleConsoleBase'
    art=Sources()
    banks=[]
    for m in inventory['maps']:
        if base not in m['prototypeCounts']:
            continue
        path=m['path']
        _,records=scene.read_map(bm.ROOT/path)
        cells=defaultdict(list)
        tables={}
        for uid,r in records.items():
            t=r['components'].get('Transform',{})
            pos=scene.finite_vector(t.get('pos','0,0'))
            key=t.get('parent'),floor(pos[0]),floor(pos[1])
            cells[key].append((uid,r,pos))
            if r['prototype']==base:
                tables[key]=uid
        assert len(tables)==3
        coverage=defaultdict(set)
        placed=[]
        for key,table in sorted(tables.items()):
            for uid,r,pos in cells[key]:
                ref=r['prototype']
                sprite=sprites[ref]
                assert not r['components'].get('Sprite'),(uid,ref)
                layers=[] if not sprite else sprite.get('layers',[])
                dx,dy=scene.finite_vector((sprite or {}).get('offset','0,0'))
                entry=dict(uid=uid,prototype=ref,cellBase=table,position=list(pos),spriteOffset=[dx,dy],
                           layers=layers)
                placed.append(entry)
                if not sprite or ref==base or 'HunterFloors' in ref:
                    continue
                for layer in layers:
                    if not layer.get('state') or layer.get('visible') is False:
                        continue
                    frame=np.asarray(art.frame(sprite['sprite'],layer['state']))
                    yy,xx=np.nonzero(frame[:,:,3])
                    cx,cy=round(32*(pos[0]+dx)),round(32*(pos[1]+dy))
                    coverage[uid].update(zip((cx-16+xx).tolist(),(cy+15-yy).tolist()))
                entry['paintedPixels']=len(coverage[uid])
        overlaps=[dict(uids=[a,b],pixels=len(coverage[a]&coverage[b])) for a in sorted(coverage)
                  for b in sorted(coverage) if b>a and coverage[a]&coverage[b]]
        banks.append(dict(path=path,placements=placed,visibleControlOverlaps=overlaps))
    assert len(banks)==2
    (GENERATED/'architecture-hunter-shuttle-console-banks.json').write_text(json.dumps(dict(banks=banks,
        note='Source-default visible layers at their saved pivots, before live appearance changes. Each map has three individual base-table sprites. The gyroscope has no source sprite.'),indent=2)+'\n')
    print([(r['path'].split('/')[-1],len(r['placements']),r['visibleControlOverlaps']) for r in banks])


if __name__=='__main__':
    main()
