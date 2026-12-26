"""Bind the three mortuary display props to existing CMU materials at their saved offsets."""
from copy import deepcopy
import json

import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_mortuary_finish import paint
from author_redux_coverage import Sources
from scene import finite_vector


def main():
    rows=json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    catalog={r['id']:r for r in json.loads((GENERATED/'all-maps/inventory.json').read_bytes())['prototypes']}
    shelves=bm.WORLD_SOURCE/'colony_architecture_hunter_shelf_equipment.yml'
    donors=[m for _,group in bm.model_files(shelves) for m in group if m.get('referencePrototype')]
    draft=GENERATED.parent/'model-alignment/drafts/hunter_mortuary_display_spear.yml'
    spear,=yaml.safe_load(draft.read_bytes())
    art=Sources()
    materials=SurfaceBatch('hunter_mortuary_props','HunterMortuaryProps','CMU3DHunterMortuaryPropArt')
    models=[]
    for row in rows:
        for item in row['projectedProps']:
            state=item['state']
            if state=='pred_mask1_ebony':
                continue
            ref=item['prototype']
            sp=catalog[ref]['sprite']
            src=sp['sprite']
            layer,=sp['layers']
            tint=layer.get('color','#FFFFFF')
            if state=='spearhunter':
                model=deepcopy(spear)
                image=art.frame(src,state)
                parts=[p for part in model['parts'] for p in paint(part,image,(0,0),materials)]
                for part in parts:
                    part['color']=tint
                model['parts']=parts
                model['spriteStates'][state]['frames'][0]['parts']=parts
                materials.credit(src,art.metadata[src])
            else:
                model=deepcopy(next(m for m in donors if m['referenceRsi']==src and m['referenceState']==state
                                    and m.get('referenceTint','#FFFFFF')==tint))
            aligned=','.join(format(round(v*32)/32,'.7f').rstrip('0').rstrip('.') or '0' for v in finite_vector(sp['offset']))
            model.update(id='CMU3DHunterMortuaryDisplay'+ref,label='Hunter display '+state.replace('_',' '),
                         sourcePrototypes=[ref],referencePrototype=ref,sourceSpriteOffset=sp['offset'],groundOffset=aligned,
                         description='Display equipment at its saved offset. Its modeled thickness is inferred. The case supplies its resting height when present.')
            models.append(model)
    assert len(models)==3
    materials.write(models)
    print(len(models),'display props;',len(materials.entries),'new material regions')


if __name__=='__main__':
    main()
