"""Build case-only Mohawk lower ramp control drafts for isolated placement review."""
from collections import defaultdict
from copy import deepcopy
import json

import yaml

import build_models as bm
from scene import finite_vector

OUTPUT = bm.ROOT/'Tools/three_d/model-alignment/drafts/colony_architecture_mohawk_lower_controls.yml'


def main():
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    groups = defaultdict(list)
    for row in catalog['prototypes']:
        sprite = row.get('sprite') or {}
        if ('CMUMohawkRampControl' in row['ancestors'] and sprite.get('layers')==[dict(state='ramp_control')]
                and finite_vector(sprite['offset'])==(0,.5)):
            groups[sprite['sprite']].append(row['id'])
    assert sum(map(len,groups.values()))==4
    source = bm.WORLD_SOURCE/'colony_architecture_mohawk_controls.yml'
    templates = {model['referenceRsi']:model for _,rows in bm.model_files(source) for model in rows
                 if model.get('referenceState')=='ramp_control'}
    models = []
    for rsi,owners in sorted(groups.items()):
        model = deepcopy(templates[rsi])
        parts = model['parts']
        model.update(id='CMU3DLowerRampSwitch'+min(owners),sourcePrototypes=sorted(owners),
                     referencePrototype=min(owners),sourceSpriteOffset='0,0.5',
                     label='Mohawk lower ramp switch',parts=parts,
                     spriteStates={'ramp_control':dict(frames=[dict(parts=parts)],delays=[1])},
                     description='The original case stays visible while the ramp moves. The mount is unresolved. No permanent backing touches the saved case. The switch face reuses the cabin control height and depth.')
        models.append(model)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
