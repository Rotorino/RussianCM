"""Read saved Hunter gallery mounts and enumerate entities at each rack and wall display."""
from collections import defaultdict
from math import floor
from pathlib import Path
import json

import build_models as bm
import scene

GENERATED = bm.ROOT/'Tools/three_d/generated'
FAMILIES = {'CMUHunterShipFixedGearWallDecor', 'CMUHunterShipFixedSkullWallDecor'}
HULL = 'CMUHunterShipWallTurfClosedWallHuntership'


def main():
    freeze = json.loads((GENERATED/'stage55-remaining-models.json').read_bytes())
    queue = {ref:count for src in freeze['remainingBySource'] for group in src['spriteFamilies']
             for ref,count in group['byPrototype'].items()}
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    owners = {row['id']:row for row in catalog['prototypes'] if FAMILIES.intersection(row['ancestors']) or
              (row['id'].startswith('CMUHunterShipPlacedObjStructurePropHunterMiscPropArmor') and row['sprite']['drawdepth']=='WallMountedItems')}
    report = []
    racks = []
    maps = [row for row in catalog['maps'] if any(ref in row['prototypeCounts'] for ref in owners)]
    for row in maps:
        path = row['path']
        _,records = scene.read_map(bm.ROOT/path)
        cells = defaultdict(list)
        for uid,r in records.items():
            xf = r['components'].get('Transform',{})
            if 'parent' in xf:
                x,y = scene.finite_vector(xf.get('pos','0,0'))
                cells[xf['parent'],x,y].append(uid)
        for (grid,x,y),members in cells.items():
            for uid in members:
                ref = records[uid]['prototype']
                if 'PredTrophyVendor' in ref or ref=='CMUHunterShipPlacedCMRackRackSouth':
                    rack = records[uid]
                    racks.append(dict(path=path,uid=uid,prototype=ref,cell=[x,y],sameCell=[dict(uid=u,prototype=records[u]['prototype']) for u in members if u!=uid],
                                      childEntities=[other for (parent,_,_),group in cells.items() if parent==uid for other in group],
                                      savedComponents=sorted(rack['components'])))
                if ref not in owners:
                    continue
                sp = owners[ref]['sprite']; dx,dy = scene.finite_vector(sp.get('offset','0,0'))
                sx,sy = floor(dx+.5),floor(dy+.5)
                hosts = []
                for i in (-1,0,1):
                    for u in cells.get((grid,x+sx+i,y+sy),()):
                        if records[u]['prototype'].startswith(HULL):
                            hosts.append(dict(uid=u,dx=sx+i,dy=sy,prototype=records[u]['prototype']))
                if not hosts:
                    # A low fixed wall decoration can be saved on the aisle tile. The
                    # adjacent wall is admissible only directly behind its painted center.
                    northern=[u for u in cells.get((grid,x+sx,y+sy+1),()) if records[u]['prototype'].startswith(HULL)]
                    if northern:
                        sy+=1
                        for i in (-1,0,1):
                            for u in cells.get((grid,x+sx+i,y+sy),()):
                                if records[u]['prototype'].startswith(HULL):
                                    hosts.append(dict(uid=u,dx=sx+i,dy=sy,prototype=records[u]['prototype']))
                report.append(dict(path=path,uid=uid,prototype=ref,origin=[x,y],grid=grid,wallRowHint=sy,
                                   source=sp['sprite'],state=sp['layers'][0]['state'],offset=[dx,dy],
                                   drawDepth=sp['drawdepth'],hosts=hosts,
                                   spriteOverride=records[uid]['components'].get('Sprite')))
    counts = defaultdict(int)
    for obj in report:
        counts[obj['prototype']]+=1
    assert all(counts[k]==queue[k] for k in owners if k in queue)
    result = dict(stage=freeze['stage'],mounts=report,racks=racks)
    (GENERATED/'architecture-hunter-gallery-inventory.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(len(report),'saved gallery decorations;',len(racks),'rack sections;',len(maps),'saves')


if __name__=='__main__':
    main()
