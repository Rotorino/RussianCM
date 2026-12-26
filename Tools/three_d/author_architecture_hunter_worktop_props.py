"""Replay the original shelf art on the matched table and rack variants."""
import json
import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_hunter_shelf_equipment import PREFIX


def main():
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={r['id']:r.get('sprite') for r in catalog['prototypes']}
    library={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_shelf_equipment.yml')
             for m in group if m['type']=='cmu3DModel'}
    models=[]
    for stem,old,new in [('PolishingRagPolishingRagSouth','Offset4x3',''),
                         ('ToolbeltFilledUtilitybeltPredSouth','', 'Offset0x11')]:
        ref='CMUHunterShipPlacedCMUYautja'+stem
        original=library[PREFIX+ref+old]
        sprite=sprites[ref+new]
        assert sprites[ref+old]|{'offset':None}==sprite|{'offset':None}
        offset=sprite.get('offset','0,0')
        ground=','.join(str(round(32*float(v))/32) for v in offset.split(','))
        models.append(dict(original,id=PREFIX+ref+new,sourcePrototypes=[ref+new],
                           referencePrototype=ref+new,sourceSpriteOffset=offset,groundOffset=ground,
                           placement='surface',description='Shares the original Hunter rack artwork and inferred thickness. The saved offset follows the current supporting rack or worktop.'))
    (bm.WORLD_SOURCE/'colony_architecture_hunter_worktop_props.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
