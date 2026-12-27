"""Check the identical Bush dispense tables against the standard desk and both window bays."""
import json
import os
from pathlib import Path
import yaml
import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED

REFS=['CMUTableReinforcedRequisitionDispenseNorth','CMUTableReinforcedRequisitionDispenseSouth']
BASE='CMTableReinforcedRequisition'
MODEL='CMU3DRequisitionDesk'


def candidate(out):
    out.mkdir(exist_ok=True,parents=True)
    path=bm.WORLD_SOURCE/'garrison_models.yml'
    desk,=[m for _,group in bm.model_files(path) for m in group if m['id']==MODEL]
    assert desk['sourcePrototypes']==[BASE]
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    records={row['id']:row for row in catalog['prototypes'] if row['id'] in [BASE,*REFS]}
    for ref in REFS:
        assert BASE in records[ref]['ancestors'] and records[ref]['sprite']==records[BASE]['sprite']
    desk.update(id='CMU3DBushDispenseDesk',sourcePrototypes=REFS,label='Bush dispense table',
                description='Stock requisition desk narrowed to .70 tile between the paired windoors. Inferred feet meet the deck. Original .86 center support retained.')
    for part in desk['parts']:
        for key in ('min','max'):
            x,y,z=map(float,part[key].split(','))
            if part['label']=='corner leg' and key=='min':
                z=0
            if 'rivet' in part['label']:
                z+=.001
            part[key]=f'{x*.70:.7f},{y:.7f},{z:.7f}'
    models=[desk]
    for _,group in bm.model_files(bm.WORLD_SOURCE/'garrison_utilities.yml'):
        for stock in group:
            if stock['id'] not in ('CMU3DHybrisaHeavyShutter','CMU3DHybrisaHeavyShutterOpen'):
                continue
            # The desk is the sill. A second floor threshold would cut through dispensed items.
            parts=[p for p in stock['parts'] if p['label']!='threshold']
            for part in parts:
                for key in ('min','max'):
                    x,y,z=map(float,part[key].split(','))
                    if z<2.48:
                        z=(.87 if part['label']=='shutter guide' else .86+(z-.055)*(2.48-.86)/(2.48-.055))
                    part[key]=f'{x},{y},{z:.7f}'
            models.append(dict(type='cmu3DModel',id=stock['id']+'Dispense',sourcePrototypes=[],
                sourceDirections=4,status='draft',label='Bush '+stock['label'],parts=parts,
                description='Co-pivot dispense counter only. The upper roll remains fixed. Guides meet .87 border rivets. Inferred bottom stop .86 at the center surface.'))
    assert len(models)==3
    from architecture_staged_batch import DRAFTS
    target=DRAFTS/'colony_architecture_ship_dispense.yml'
    target.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')
    return target


if __name__=='__main__':
    candidate(Path(os.environ['TEMP'])/'cmu-architecture-ship-dispense')
