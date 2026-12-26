"""Assemble complete prefab huts and their map-painted roof, fascia and trim sections."""
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_prefabs.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyPrefabs'


def main():
    ART.mkdir(parents=True,exist_ok=True)
    occupied,bound,previous=set(),set(),{}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and 'Prefab' not in data:
            continue
        for entry in yaml.load(data,Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                bound.update(entry.get('sourcePrototypes',[]))
            if entry['type']=='cmu3DSurface':
                occupied.add(entry['atlasIndex'])
                if path==OUTPUT:
                    previous[entry['id']]=entry['atlasIndex']
    free=iter(i for i in range(15000,16000) if i not in occupied)
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode() for x in re.findall(rb'(?m)^- proto: (\w*Prefab\w*)\s*$',path.read_bytes()))
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    models,surfaces,credits=[],{},set()
    for uid in sorted(placed-bound):
        if uid not in kinds['entity'] or not kinds['entity'][uid]['_source'].endswith('/Structures/prefabs.yml'):
            continue
        entity=resolver.resolve(uid)
        if 'RMCPrefabGreebleBase' in entity['_ancestors']:
            continue
        c=component_map(entity)
        s=c['Sprite']
        rsi,state=s['sprite'],s['state']
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        assert {'name':state} in meta['states']
        im=Image.open(folder/(state+'.png')).convert('RGBA')
        size=im.width
        assert im.height==size and size in (32,64)
        trim=uid.endswith('Top') or state in ('fab_3','fab_4','fab_5')
        front=state in ('fab_1','fab_2','fab_9','fab_10')
        parts=[]
        def painted(image,role,geometry,axis):
            for l,t,r,b,crop in opaque_rects(image):
                art='CMU3DPrefabArt'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
                if art not in surfaces:
                    crop.save(ART/(art+'.png'))
                    surfaces[art]=dict(type='cmu3DSurface',id=art,atlasIndex=previous[art] if art in previous else next(free),
                        texture=f'/Textures/CMU14/ThreeD/ColonyPrefabs/{art}.png')
                low,high=geometry(l,t,r,b)
                parts.append(box(f'{role} {l}.{t}',low,high,'#FFFFFF',surface=art,surfaceAxis=axis))
        if trim:
            painted(im,'rear canopy trim',lambda l,t,r,b:((l/32-.5,(size-b)/32-.5,2.69),
                    (r/32-.5,(size-t)/32-.5,2.75)),'XY')
        else:
            if size==64:
                roof=im.crop((0,0,64,32))
                painted(roof,'fabric canopy',lambda l,t,r,b:((l/32-.5,1.5-2*b/32,2.65),
                        (r/32-.5,1.5-2*t/32,2.75)),'XY')
            elif not front:
                painted(im,'fabric canopy',lambda l,t,r,b:((l/32-.5,.5-b/32,2.65),(r/32-.5,.5-t/32,2.75)),'XY')
            if size==64 or front:
                facade=im.crop((0,size-32,size,size))
                painted(facade,'cladding',lambda l,t,r,b:((l/32-.5,-.50,2.65*(32-b)/32),
                        (r/32-.5,-.42,2.65*(32-t)/32)),'XZ')
            for x in (-.47,size/32-.57):
                parts.append(box('support rod',(x,-.42,0),(x+.04,-.37,2.65),'#4D4847'))
        models.append(dict(type='cmu3DModel',id='CMU3DColony'+uid,label=uid+' prefab section',status='draft',
            sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,referenceState=state,parts=parts,
            description='Original prefab canopy, painted wall or rear trim section, positioned at its map anchor. '
                        'Fabric thickness, support rods and elevation inferred. See SOURCES_COLONY_PREFABS.md.'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    note=bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_PREFABS.md'
    note.write_text('# Colony prefabricated huts\n\nComplete 64-pixel huts use the top half as a two-tile canopy '
                    'and the lower half as the painted outer wall. Individual 32-pixel modules follow the same '
                    'cladding, roof and rear trim roles. Transparent trim pixels leave gaps in the physical cap. '
                    'Heights, support rods and material thickness are inferred.\n\n'+'\n\n'.join(sorted(credits))+'\n',
                    encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(f'{len(models)} prefab hut sections, {len(surfaces)} original crops.')


if __name__=='__main__':
    main()
