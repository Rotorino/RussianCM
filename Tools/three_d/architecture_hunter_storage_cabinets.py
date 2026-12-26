"""Read Hunter cabinet storage fill, saved containers, door layers and surrounding furnishings."""
import argparse
import json
from collections import Counter,defaultdict
from math import floor

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(power=False):
    queue=json.loads((GENERATED/'architecture-ship-assembly-queue.json').read_bytes())
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    targets=defaultdict(dict)
    prefixes = ('CMUHunterShipPlacedCMSMESBasic',) if power else ('CMUHunterShipMeatLocker','CMUHunterShipYautjaGroceryFridge')
    for group in queue['placements'].values():
        for path,uid,ref in group:
            if ref.startswith(prefixes):
                targets[path][uid]=ref
    refs={r for t in targets.values() for r in t.values()}
    defaults=furniture_defaults(refs,catalog)
    families={}
    for ref in sorted(refs):
        c=defaults[ref]
        if power:
            assert c['Smes']['staticOverlayStates'] is True
            families[ref]=dict(sprite=c['Sprite'],smes=c['Smes'],battery=c.get('Battery'),
                               monitoring=c.get('PowerMonitoringDevice'),fixtures=c.get('Fixtures'))
            continue
        families[ref]=dict(sprite=c['Sprite'],visuals=c.get('EntityStorageVisuals'),initialContents=c.get('StorageFill',{}).get('contents',[]),
                           closeOnMapInit='EntityStorageCloseOnMapInit' in c,
                           storage=c.get('EntityStorage'),fixtures=c.get('Fixtures'))
    rows=[]
    for path,wanted in targets.items():
        _,records=scene.read_map(bm.ROOT/path)
        cells=defaultdict(list)
        for uid,r in records.items():
            t=r['components'].get('Transform',{})
            if 'parent' not in t:
                continue
            x,y=scene.finite_vector(t.get('pos','0,0'))
            cells[t['parent'],floor(x),floor(y)].append((uid,r['prototype'],x,y))
        for uid,ref in wanted.items():
            r=records[uid]
            assert r['prototype']==ref
            c=r['components']
            t=c['Transform']
            x,y=scene.finite_vector(t['pos'])
            neighbors=[]
            for ix in range(floor(x)-1,floor(x)+2):
                for iy in range(floor(y)-1,floor(y)+2):
                    for v,proto,px,py in cells[t['parent'],ix,iy]:
                        if v!=uid:
                            neighbors.append(dict(uid=v,prototype=proto,delta=[px-x,py-y]))
            rows.append(dict(path=path,uid=uid,prototype=ref,position=[x,y],components=c,neighbors=neighbors))
    report=dict(families=families,placements=rows,states=Counter(families[r['prototype']]['sprite']['layers'][0]['state'] for r in rows))
    file='architecture-hunter-power-cabinets.json' if power else 'architecture-hunter-storage-cabinets.json'
    (GENERATED/file).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(len(rows),'cabinets;',len(families),'wrappers;',report['states'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--power',action='store_true')
    main(parser.parse_args().power)
