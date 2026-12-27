"""Build the missing stable curtain poses, including their prototype and layer tints."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from PIL import Image, ImageColor
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from inventory import Resolver, component_map, load_prototypes

ROOT = bm.ROOT
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_curtains.yml'
TEXTURES = ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyCurtains'
NOTE = ROOT / 'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_CURTAINS.md'


def main():
    kinds, _, _ = load_prototypes(ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    placed=set()
    for path in (ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(k.decode().strip().strip('"\'') for k in re.findall(rb'(?m)^- proto:[ \t]*([^\r\n]*)',path.read_bytes()))
    models, bound, used, previous = {}, {}, set(), {}
    for path in sorted(bm.WORLD_SOURCE.glob('*.yml')):
        for row in yaml.load(path.read_text(encoding='utf-8-sig'),Loader=yaml.CSafeLoader):
            if row['type']=='cmu3DSurface':
                used.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
            if row['type']=='cmu3DModel' and path!=OUTPUT:
                models[row['id']]=row
                for ref in row.get('sourcePrototypes',[]):
                    bound[ref]=row
    slots=iter(i for i in range(16000,18000) if i not in used)
    groups=defaultdict(lambda:defaultdict(list))
    matching={}
    for uid in sorted(placed):
        if 'Curtain' not in uid or uid not in kinds['entity']:
            continue
        e=resolver.resolve(uid)
        pinned=uid.startswith('CMUHunterShipPlacedRMCCurtainBase')
        if 'BaseCurtains' not in e['_ancestors'] and not pinned:
            continue
        c=component_map(e)
        s=c['Sprite']
        layers=s.get('layers',[])
        if pinned:
            assert s['noRot'] and s['enableOverrideDir'] and s['overrideDir']=='South'
            assert not {'Airlock','Firelock'}.intersection(c) and len(layers)==2
            assert layers[1]['visible'] is False and layers[1]['map']==['enum.DoorVisualLayers.BaseUnlit']
        if len(layers)!=(2 if pinned else 1) or layers[0].get('map')!=['enum.DoorVisualLayers.Base']:
            continue
        door=c['Door']
        key=(s['sprite'], s.get('color','#FFFFFF').upper(), layers[0].get('color','#FFFFFF').upper(),
             door.get('closedSpriteState','closed'),door.get('openSpriteState','open'),pinned)
        if uid in bound:
            if bound[uid].get('alternateDoorModel'):
                matching[key]=bound[uid]
            continue
        groups[key][c['Door'].get('state','Closed')].append(uid)
    rows, surfaces, credits = [], {}, set()
    TEXTURES.mkdir(parents=True,exist_ok=True)
    for key,poses in groups.items():
        rsi,sprite_tint,layer_tint,closed_state,open_state,pinned=key
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
        states={s['name']:s for s in meta['states']}
        tint='#'+''.join(f'{round(s*l/255):02X}' for s,l in zip(ImageColor.getrgb(sprite_tint),ImageColor.getrgb(layer_tint)))
        name='CMU3DCurtain'+next(ref for ids in poses.values() for ref in ids)
        template=matching.get(key)
        for pose,other in [('Closed','Open'),('Open','Closed')]:
            state=closed_state if pose=='Closed' else open_state
            assert states[state].get('directions',1)==1 and 'delays' not in states[state]
            if template:
                source=template if template.get('doorState','Closed')==pose else models[template['alternateDoorModel']]
                row=deepcopy(source)
            else:
                image=Image.open(folder/(state+'.png')).convert('RGBA')
                assert image.size==(32,32)
                parts=[]
                for col in range(0,32,4):
                    strip=image.crop((col,0,col+4,32))
                    for l,t,r,b,crop in opaque_rects(strip):
                        art='CMU3DCurtainFold'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:16]
                        if art not in surfaces:
                            crop.save(TEXTURES/(art+'.png'))
                            surfaces[art]=dict(type='cmu3DSurface',id=art,
                                atlasIndex=previous[art] if art in previous else next(slots),
                                texture=f'/Textures/CMU14/ThreeD/ColonyCurtains/{art}.png')
                        y=-.425 if col%8==0 else -.445
                        parts.append(dict(label=f'fabric {col+l}.{t}',
                            min=f'{(col+l)/32-.5}, {y-.012:.4f}, {(32-b)*2.4/32:.6f}',
                            max=f'{(col+r)/32-.5}, {y+.012:.4f}, {(32-t)*2.4/32:.6f}',
                            color=tint,surface=art,surfaceAxis='XZ'))
                row=dict(type='cmu3DModel',label=next(ref for ids in poses.values() for ref in ids)+' '+state,
                    status='draft',referenceRsi=rsi,referenceState=state,referenceTint=tint,bakedSpriteTint=sprite_tint,
                    useEntityRotation=not pinned,parts=parts,description='Shallow fabric folds with exact source color and '
                    'alpha crops. Cloth height and thickness inferred. See SOURCES_COLONY_CURTAINS.md.')
            row.update(id=name+pose,alternateDoorModel=name+other,doorState=pose,sourcePrototypes=poses.get(pose,[]),
                       referencePrototype=next(ref for ids in poses.values() for ref in ids))
            rows.append(row)
    OUTPUT.write_text(yaml.safe_dump([*rows,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    bm.surfaces.load_surfaces.cache_clear()
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    doc=('The curtain state pairs use the two stable source poses. Fabric strips use the source alpha, print and '
         'tints. Where the same fabric already has an assembly, its dimensions and mount rules are retained in '
         'both poses. New cloth uses an inferred height of 2.4 tiles. The RSI has no transition frames.\n\n'
         +'\n\n'.join(sorted(credits))+'\n')
    NOTE.write_text('# Colony curtain poses\n\n'+doc,encoding='utf-8')
    (TEXTURES/'LICENSE.txt').write_text('\n\n'.join(sorted(credits))+'\n',encoding='utf-8')
    print(f'{len(rows)} curtain poses, {sum(len(m["sourcePrototypes"]) for m in rows)} exact prototypes.')


if __name__=='__main__':
    main()
