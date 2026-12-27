"""Reconstruct the F84 Owl's Normandy hull and three directional dropship hatches."""
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_glazing import color_blocks
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_normandy.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/NormandyHatches'
PROTOS = ('CMNormandyWall32','CMNormandyCockpit','CMNormandyDoor','CMNormandyDoorAft')


def main():
    ART.mkdir(parents=True,exist_ok=True)
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    occupied,previous=set(),{}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        text=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in text and 'CMNormandy' not in text:
            continue
        for row in yaml.load(text,Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                assert not set(PROTOS).intersection(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    free=iter(i for i in range(19600,20480) if i not in occupied)
    models,surfaces,credits=[],{},set()
    placements={}
    owl=bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Dropships/f84owl.yml'
    for proto in PROTOS:
        group=re.search(rb'(?ms)^- proto: '+proto.encode()+rb'\r?\n(.*?)(?=^- proto: |\Z)',owl.read_bytes())
        assert group and b'type: Sprite' not in group[1]
        placements[proto]=group[1].count(b'  - uid:')
        c=component_map(resolver.resolve(proto))
        s=c['Sprite']
        rsi=s['sprite']
        door=c.get('Door')
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        w,h=meta['size']['x'],meta['size']['y']
        assert (w,h) in ((32,32),(96,96))
        states={x['name']:x for x in meta['states']}
        poses={'Closed':door['closedSpriteState'],'Open':door['openSpriteState']} if door else {'Hull':str(s['state'])}
        for pose,state in poses.items():
            assert states[state]=={'name':state,'directions':4}
            sheet=Image.open(folder/(state+'.png')).convert('RGBA')
            names=['CMU3DF84'+proto+pose+d for d in ('South','North','East','West')]
            for direction,uid in enumerate(names):
                left=w*(direction%(sheet.width//w))
                top=h*(direction//(sheet.width//w))
                frame=sheet.crop((left,top,left+w,top+h))
                mask=frame.getchannel('A').point(lambda a:255 if a>=128 else 0)
                parts=[]
                if mask.getbbox():
                    silhouette=Image.new('RGBA',(w,h),'white')
                    silhouette.putalpha(mask)
                    projected=Image.new('L',(w,h))
                    for l,t,r,b,_ in color_blocks(silhouette):
                        projected.paste(255,(l,t,r,b))
                        color=max((n,p[:3]) for n,p in frame.crop((l,t,r,b)).getcolors(w*h) if p[3]>=128)[1]
                        parts.append(box(f'hull frame {l}.{t}',((l-w/2)/32,(h/2-b)/32,0),
                                         ((r-w/2)/32,(h/2-t)/32,2.73),'#%02X%02X%02X'%color))
                    assert projected.tobytes()==mask.tobytes()
                    # Crop away clear margins on the 96px cargo door to keep the
                    # box and its picking bounds inside the actual hatch footprint.
                    l,t,r,b=mask.getbbox()
                    skin=frame.crop((l,t,r,b))
                    art='CMU3DF84Skin'+sha256(bytes(skin.size)+skin.tobytes()).hexdigest()[:20]
                    if art not in surfaces:
                        skin.save(ART/(art+'.png'))
                        surfaces[art]=dict(type='cmu3DSurface',id=art,atlasIndex=previous[art] if art in previous else next(free),
                            texture=f'/Textures/CMU14/ThreeD/NormandyHatches/{art}.png')
                    parts.append(box('original exterior',((l-w/2)/32,(h/2-b)/32,2.73),
                        ((r-w/2)/32,(h/2-t)/32,2.75),'#FFFFFF',surface=art,surfaceAxis='XY'))
                else:
                    assert proto=='CMNormandyWall32' and direction in (2,3)
                    parts.append(box('clear source pose',(-.001,-.001,0),(.001,.001,.002),'#FFFFFF00'))
                model=dict(type='cmu3DModel',id=uid,label=proto+' '+pose.lower(),status='draft',
                    sourcePrototypes=[proto] if direction==0 and pose!='Open' else [],referencePrototype=proto,
                    referenceRsi=rsi,referenceState=state,referenceDirection=direction,directionalModels=names,
                    sourceDirections=4,useEntityRotation=True,yawOffset=(0,-180,-90,90)[direction],parts=parts,
                    description='Directional source skin on a solid hatch footprint. Clear source frames and the '
                                'opening follow the original. Height and hidden surfaces are inferred. '
                                'See SOURCES_F84_NORMANDY.md.')
                if door:
                    alt='Closed' if pose=='Open' else 'Open'
                    model.update(doorState=pose,alternateDoorModel=names[direction].replace(proto+pose,proto+alt))
                models.append(model)
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    note=bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_F84_NORMANDY.md'
    note.write_text('# Normandy structures on the F84 Owl\n\nEach source direction has its own frame geometry '
        'and yaw correction. The cargo hatch occupies three tiles. Wall 32 has clear east and west source '
        'frames. A fully transparent part represents those directions. The crew, cargo and cockpit hatches '
        'use reciprocal closed and open poses. These capture the ordinary base layer. Animated transitions, '
        'denials, lock lights, electrical sparks and maintenance overlays require dynamic layer composition. '
        'The four prototypes have no saved Sprite overrides aboard this map.\n\n'+'\n'.join(sorted(credits))+'\n',
        encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(len(models),'Normandy directional and stable poses. Owl placements',placements)


if __name__=='__main__':
    main()
