"""Replay architecture single-layer models against actual saved components and source facing."""
from collections import Counter
import math
import re

import yaml

import build_models as bm
from inventory import Resolver,component_map,load_prototypes,load_yaml
from scene import normalize_tint,radians
from sprite_states import saved_pose


def main():
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    migrations=load_yaml((bm.ROOT/'Resources/migration.yml').read_text(encoding='utf-8-sig'))
    models={}
    for name in ('field_barriers','barricades','railings','structural_frames'):
        path=bm.WORLD_SOURCE/('colony_architecture_'+name+'.yml')
        for row in yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader):
            if row.get('spriteStates'):
                models[row['id']]=row
    roots={ref:m for m in models.values() for ref in m['sourcePrototypes']}
    defaults={ref:component_map(resolver.resolve(ref)) for ref in roots}
    states=Counter()
    failures=Counter()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        for group in re.split(rb'(?m)^- proto: ',path.read_bytes())[1:]:
            raw,_,body=group.partition(b'\n')
            uid=raw.decode().strip().strip('"')
            ref=migrations.get(uid,uid)
            if ref not in roots:
                continue
            for entity in load_yaml(body.decode())['entities']:
                saved={c['type']:c for c in entity.get('components',[])}
                model=roots[ref]
                if dirs:=model.get('directionalModels'):
                    turn=radians(saved.get('Transform',{}).get('rot',defaults[ref]['Transform'].get('rot',0)))
                    model=models[dirs[(0,2,1,3)[math.floor(turn/(math.pi/2)+.5)%4]]]
                state,why=saved_pose(model,defaults[ref],saved,normalize_tint)
                if state:
                    states[ref]+=1
                else:
                    failures[ref,why]+=1
    for ref in sorted(roots):
        print(ref,states[ref])
    print('Matched',sum(states.values()),'Fallbacks',dict(failures))
    assert sum(states[ref] for ref in ('RMCBarricadeHandrailAltDrawdepth','RMCBarricadeWood','RMCBarricadeHybrisaCenterRoad'))==1794


if __name__=='__main__':
    main()
