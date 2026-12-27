"""Bind the remaining Mohawk stations to matching proven seat profiles."""
from copy import deepcopy
import json
import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources


def main():
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    seats=[r for r in rows if r['sprite'].endswith('/seats.rsi')]
    assert len(seats)==8
    documents=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_mohawk_seats.yml'))
    templates=[m for _,group in documents for m in group if m['type']=='cmu3DModel']
    art=Sources()
    models=[]
    for kind,state,folder in [('Midway','passenger_chair','midway'),('NavyOmaha','command_chair','mohawk_navy')]:
        selected=[r for r in seats if r['sprite'].endswith('/'+folder+'/seats.rsi')]
        source,={r['sprite'] for r in selected}
        refs=sorted({r['prototype'] for r in selected})
        assert len(refs)==2 and len(selected)==4
        poses=[m for m in templates if m['referenceState']==state and m['sourceSpriteOffset']=='0, 0']
        assert len(poses)==(4 if kind=='Midway' else 2)
        names={m['id']:'CMU3DMohawkCabinSeat'+kind+'Station'+('South','North','East','West')[m['referenceDirection']] for m in poses}
        for template in poses:
            direction=template['referenceDirection']
            for pose in template['spriteStates']:
                actual=art.frame(source,pose,direction)
                original=art.frame(template['referenceRsi'],pose,direction)
                assert actual.size==original.size and actual.tobytes()==original.tobytes(),(pose,direction)
            m=deepcopy(template)
            m.update(id=names[m['id']],referencePrototype=refs[0],referenceRsi=source,
                     directionalModels=[names.get(s,'') for s in template['directionalModels']],
                     sourcePrototypes=refs if template['sourcePrototypes'] else [],
                     description='Saved station chair. All visible frame pixels match the Omaha profile, including restraint states. Same inferred pan, frame and mounting depths. Uses the original station RSI and cabin deck fit.')
            models.append(m)
    assert sum(len(m['sourcePrototypes']) for m in models)==4
    # No new atlas entries. Reuse the exact original painted surfaces and their attribution.
    (bm.WORLD_SOURCE/'colony_architecture_mohawk_station_seats.yml').write_text(
        yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')


if __name__=='__main__':
    main()
