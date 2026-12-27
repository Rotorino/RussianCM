"""Survey globe pedestals, preserved specimens and animated vats in the saved ship."""
import json
from collections import Counter

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from measure_architecture_hunter_cooling import survey


def main():
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    prefix = 'CMUHunterShipPlacedCMUYautjaStructureYautjaMachines'
    refs = {p['id']:p['sprite'] for p in catalog['prototypes'] if
            p['instanceCount'] and p['id'].startswith(tuple(prefix+s for s in ('Globe','Vat','TankHugger')))}
    assert len(refs)==6
    rows = survey(catalog,set(refs))
    for row in rows:
        sprite = refs[row['prototype']]
        assert sprite['sprite']==SOURCE and sprite['overrideDir']=='South'
        layer,=sprite['layers']
        row['state']=layer['state']
    assert Counter(r['state'] for r in rows)=={'globe':7,'vat':3,'tank_hugger':6}
    (GENERATED/'architecture-hunter-exhibits.json').write_text(
        json.dumps(dict(placements=rows,sprites=refs),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
