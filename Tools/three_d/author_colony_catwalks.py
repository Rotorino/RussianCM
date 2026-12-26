"""Build exact open deck geometry from the original grate and catwalk masks."""
from collections import defaultdict
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_catwalks.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyCatwalks'


def main():
    ART.mkdir(parents=True,exist_ok=True)
    previous,occupied,bound={},set(),set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and 'Catwalk' not in data and 'RMCGrate' not in data:
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    slots=iter(i for i in range(11000,12000) if i not in occupied)
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode() for x in re.findall(rb'(?m)^- proto: (\w*(?:Catwalk|Grate)\w*)\s*$',path.read_bytes()))
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    groups=defaultdict(list)
    for proto in sorted(placed-bound):
        if proto not in kinds['entity']:
            continue
        entity=resolver.resolve(proto)
        if 'CMCatwalk' not in entity['_ancestors']:
            continue
        s=component_map(entity)['Sprite']
        if set(s)-{'type','sprite','state','drawdepth','noRot'}:
            continue
        groups[s['sprite'],s['state'],s.get('noRot',False)].append(proto)
    models,surfaces,credits=[],{},set()
    for (rsi,state,no_rot),refs in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        if {'name':state} not in meta['states']:
            continue
        im=Image.open(folder/(state+'.png')).convert('RGBA')
        assert im.size==(32,32)
        parts=[]
        projected=Image.new('RGBA',im.size)
        for l,t,r,b,crop in opaque_rects(im):
            art='CMU3DGratingSteel'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
            if art not in surfaces:
                crop.save(ART/(art+'.png'))
                surfaces[art]=dict(type='cmu3DSurface',id=art,atlasIndex=previous[art] if art in previous else next(slots),
                    texture=f'/Textures/CMU14/ThreeD/ColonyCatwalks/{art}.png')
            rim=l==0 or t==0 or r==32 or b==32
            top=.035 if rim else .030
            parts.append(box(f'grate bar {l}.{t}',(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,top),
                             '#FFFFFF',surface=art,surfaceAxis='XY'))
            projected.paste(crop,(l,t))
        assert projected.getchannel('A').tobytes()==im.getchannel('A').tobytes()
        models.append(dict(type='cmu3DModel',id='CMU3DColonyGrating'+refs[0],label=state.replace('_',' '),
            status='draft',sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,referenceState=state,
            useEntityRotation=not no_rot,parts=parts,description='Every painted deck bar is solid and every source '
                'opening remains clear through the deck. The perimeter follows the existing 0.035-tile grate height.'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print([(m['sourcePrototypes'],len(m['parts'])) for m in models])


if __name__=='__main__':
    main()
