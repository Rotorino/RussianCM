"""Build stable poses for the rune door, inflatable barrier and two timber closures."""
import json
from hashlib import sha256

from PIL import Image
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_material_doors.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/MaterialDoors'
PROTOS=('RMCSandstoneDoor','CMUInflatableDoor','WoodDoor','FenceWoodHighGate')


def main():
    occupied,previous=set(),{}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and not any(p in data for p in PROTOS):
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                assert not set(PROTOS).intersection(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    free=iter(i for i in range(9500,10000) if i not in occupied)
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    ART.mkdir(parents=True,exist_ok=True)
    models,surfaces,credits=[],{},set()
    for uid in PROTOS:
        c=component_map(resolver.resolve(uid))
        door,s=c['Door'],c['Sprite']
        assert len(s['layers'])==1 and s['layers'][0]['map']==['enum.DoorVisualLayers.Base']
        rsi=s['sprite']
        tint=s.get('color','#FFFFFF')
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        for pose,other in [('Closed','Open'),('Open','Closed')]:
            state=door.get(pose.lower()+'SpriteState',pose.lower())
            desc=next(x for x in meta['states'] if x['name']==state)
            assert 'delays' not in desc and meta['size']=={'x':32,'y':32}
            image=Image.open(folder/(state+'.png')).convert('RGBA').crop((0,0,32,32))
            parts=[]
            height=1.45 if uid=='FenceWoodHighGate' else 2.6
            for strip in range(0,32,4):
                for l,t,r,b,crop in opaque_rects(image.crop((strip,0,strip+4,32))):
                    art='CMU3DMaterialDoorArt'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
                    if art not in surfaces:
                        crop.save(ART/(art+'.png'))
                        surfaces[art]=dict(type='cmu3DSurface',id=art,atlasIndex=previous[art] if art in previous else next(free),
                            texture=f'/Textures/CMU14/ThreeD/MaterialDoors/{art}.png')
                    radius={'RMCSandstoneDoor':.16,'CMUInflatableDoor':.11,'WoodDoor':.085,'FenceWoodHighGate':.05}[uid]
                    if uid=='CMUInflatableDoor' and strip in (4,8,20,24):
                        radius+=.04
                    parts.append(box(f'face {l+strip}.{t}',((l+strip)/32-.5,-radius,(32-b)*height/32),
                                     ((r+strip)/32-.5,radius,(32-t)*height/32),tint,surface=art,surfaceAxis='XZ'))
            model=dict(type='cmu3DModel',id='CMU3DMaterial'+uid+pose,label=uid+' '+pose.lower(),status='draft',
                sourcePrototypes=[uid] if door.get('state','Closed')==pose else [],referencePrototype=uid,
                referenceRsi=rsi,referenceState=state,sourceDirections=desc.get('directions',1),referenceTint=tint,
                bakedSpriteTint=tint,useEntityRotation=True,alternateDoorModel='CMU3DMaterial'+uid+other,
                doorState=pose,parts=parts,description='Original single-layer stable door pose, preserving its '
                    'open passages and material tint. Height and depth inferred. See SOURCES_MATERIAL_DOORS.md.')
            models.append(model)
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    note=bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_MATERIAL_DOORS.md'
    note.write_text('# Material door poses\n\nStable states retain their painted source silhouette. The inflatable '
                    'barrier uses deeper inflated ribs. The timber gate follows the height of the adjacent pickets. '
                    'The gate changes state immediately. Other doors use the shared transition fallback.\n\n'
                    +'\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(len(models),'material door poses.')


if __name__=='__main__':
    main()
