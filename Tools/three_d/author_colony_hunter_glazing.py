"""Restore the fixed framed window shapes from the Hunter ship import."""
from collections import defaultdict
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_glazing import layer
from inventory import Resolver, component_map, load_prototypes
from layout import connected_parts

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_hunter_glazing.yml'


def window_shape(folder, prefix, mask):
    straight=Image.open(folder/(prefix+'12.png')).convert('RGBA')
    isolated=Image.open(folder/(prefix+'0.png')).convert('RGBA')
    assert straight.size==isolated.size==(32,32)
    rail=2.6*10/32
    parts=layer('sill',straight.crop((0,22,32,32)),16,5,-.5,.5,0,rail,.13)
    parts+=layer('glazing',straight.crop((0,0,32,22)),16,8,-.5,.5,rail,2.6,.028,130)
    for x,flag in [(0,8),(28,4)]:
        parts+=layer('end',isolated.crop((x,0,x+4,22)),2,8,x/32-.5,(x+4)/32-.5,rail,2.6,.10,omit=flag)
    shape=connected_parts(parts,mask)
    for p in shape:
        for key in ('min','max'):
            p[key]=', '.join(f'{v:.7f}' for v in p[key])
        p.pop('omitWhenConnected',None)
    return shape


def main():
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    refs=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        refs.update(v.decode() for v in re.findall(rb'(?m)^- proto: (CMUHunterShipObjStructureWindowFramed\w+)\s*$',path.read_bytes()))
    groups=defaultdict(list)
    for ref in sorted(refs):
        c=component_map(resolver.resolve(ref))
        s=c['Sprite']
        if 'IconSmooth' in c:
            continue
        assert s.get('enableOverrideDir') and s.get('overrideDir')=='South' and s.get('noRot')
        assert len(s['layers'])==1 and set(s['layers'][0])=={'state'} and 'color' not in s
        groups[s['sprite'],s['layers'][0]['state']].append(ref)
    models,credits=[],set()
    for (rsi,state),protos in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        assert {'name':state} in meta['states']
        mask=int(state.removeprefix('pred_window'))
        shape=window_shape(folder,"pred_window",mask)
        models.append(dict(type='cmu3DModel',id='CMU3DHunterFixedGlazing'+str(mask),label='Hunter ship hull window '+str(mask),
            status='draft',sourcePrototypes=protos,referencePrototype=protos[0],referenceRsi=rsi,referenceState=state,
            useEntityRotation=False,parts=shape,
            description='Fixed imported hull window. The explicit source connection mask sets the shape and free ends. '
                        'Glass opacity, height and depth inferred. See SOURCES_HUNTER_FIXED_GLAZING.md.'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    note=bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_HUNTER_FIXED_GLAZING.md'
    note.write_text('# Fixed Hunter hull glazing\n\nThe imported single-direction states encode permanent '
                    'cardinal connections. The sill and glass are sampled from the straight source elevation and '
                    'free ends from its isolated state. Imported hull prototypes explicitly disable sprite rotation. '
                    'Only prototypes without a runtime smoothing component use these fixed assemblies.\n\n'
                    +'\n\n'.join(sorted(credits))+'\n',encoding='utf-8')
    print(len(models),'fixed Hunter shapes',sum(map(len,groups.values())),'exact imports.')


if __name__=='__main__':
    main()
