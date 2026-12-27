"""Build offset multi-tile Mohawk wing hardpoints and landing gear from the original layers."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_glazing import color_blocks
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_mohawk_sections.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/MohawkSections'


def main():
    ART.mkdir(parents=True,exist_ok=True)
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode() for x in re.findall(rb'(?m)^- proto: (CMUMohawk\w+)\s*$',path.read_bytes()))
    occupied,previous,bound=set(),{},set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and 'Mohawk' not in data:
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    free=iter(i for i in range(19900,20480) if i not in occupied)
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    groups=defaultdict(list)
    for proto in sorted(placed-bound):
        if proto not in kinds['entity']:
            continue
        ent=resolver.resolve(proto)
        s=component_map(ent).get('Sprite',{})
        layers=s.get('layers',[])
        if len(layers)!=1 or set(layers[0])!={'state'} or layers[0]['state'] not in ('wingpoint_left','wingpoint_right','landing_gear'):
            continue
        if set(s)-{'type','sprite','layers','offset','drawdepth'} or not s.get('offset'):
            continue
        groups[s['sprite'],layers[0]['state'],s['offset']].append(proto)
    models,surfaces,credits=[],{},set()
    for (rsi,state,offset),protos in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        desc=next(x for x in meta['states'] if x['name']==state)
        directions=desc.get('directions',1)
        assert directions in (1,4) and 'delays' not in desc
        size=meta['size']['x']
        assert size==meta['size']['y'] and size in (64,96)
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        dx,dy=map(float,offset.split(','))
        names=['CMU3DWide'+protos[0]+end for end in ('','North','East','West')[:directions]]
        for d,uid in enumerate(names):
            x=size*(d%(sheet.width//size))
            y=size*(d//(sheet.width//size))
            frame=sheet.crop((x,y,x+size,y+size))
            ax,ay=((dx,dy),(-dx,-dy),(-dy,dx),(dy,-dx))[d]
            def xy(l,t):
                return ax+(l-size/2)/32,ay+(size/2-t)/32
            mask=frame.getchannel('A').point(lambda v:255 if v>=128 else 0)
            shape=Image.new('RGBA',frame.size,'white')
            shape.putalpha(mask)
            rects=list(color_blocks(shape))
            assert 0<len(rects)<128,(protos[0],len(rects))
            z0,z1=(0,.40) if state=='landing_gear' else (2.25,2.65)
            parts=[]
            for l,t,r,b,_ in rects:
                rgb=max((n,p[:3]) for n,p in frame.crop((l,t,r,b)).getcolors(size*size) if p[3]>=128)[1]
                parts.append(box(f'section {l}.{t}',(*xy(l,b),z0),(*xy(r,t),z1),'#%02X%02X%02X'%rgb))
            l,t,r,b=mask.getbbox()
            crop=frame.crop((l,t,r,b))
            art='CMU3DWideMohawkArt'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
            if art not in surfaces:
                crop.save(ART/(art+'.png'))
                surfaces[art]=dict(type='cmu3DSurface',id=art,atlasIndex=previous[art] if art in previous else next(free),
                    texture=f'/Textures/CMU14/ThreeD/MohawkSections/{art}.png')
            parts.append(box('source outer skin',(*xy(l,b),z1),(*xy(r,t),z1+.02),'#FFFFFF',surface=art,surfaceAxis='XY'))
            model=dict(type='cmu3DModel',id=uid,label=state.replace('_',' '),status='draft',sourcePrototypes=protos if d==0 else [],
                referencePrototype=protos[0],referenceRsi=rsi,referenceState=state,sourceDirections=directions,
                sourceSpriteOffset=offset,sourceSpriteRotates=True,useEntityRotation=True,groundOffset='0, 0',placement='floor',
                spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},parts=parts,
                description='Multi-tile section follows the original silhouette and sprite pivot. Landing gear is '
                            'mounted at ground level and wing brackets beneath the hull lip. Depth and elevation inferred.')
            if directions==4:
                model.update(directionalModels=names,referenceDirection=d,yawOffset=(0,-180,-90,90)[d])
            models.append(model)
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(len(models),'wide Mohawk poses for',sum(map(len,groups.values())),'exact structures.')


if __name__=='__main__':
    main()
