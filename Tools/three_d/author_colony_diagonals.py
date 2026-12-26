"""Rebuild both diagonal wall states for every cardinal direction."""
from copy import deepcopy
from hashlib import sha256
import json

from PIL import Image
import yaml

import build_models as bm
from author_colony_glazing import color_blocks
from author_ship_hulls import box, hull_parts
from inventory import Resolver, component_map, load_prototypes

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_diagonals.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyDiagonals'
PROTOS=('WallShuttleDiagonal','WallPlastitaniumDiagonalIndestructible','WallReinforcedDiagonal','ShuttleWindowDiagonal')


def main():
    ART.mkdir(parents=True,exist_ok=True)
    occupied,previous=set(),{}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and 'Diagonal' not in data:
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                assert not set(PROTOS).intersection(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    free=iter(i for i in range(19800,20480) if i not in occupied)
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models,surfaces,credits=[],{},set()
    def surface(image):
        # Keep names of existing full-size caps stable; include dimensions in
        # smaller crops so identical flattened byte streams cannot collide.
        payload=image.tobytes() if image.size==(32,32) else bytes(image.size)+image.tobytes()
        art='CMU3DDiagonalCap'+sha256(payload).hexdigest()[:20]
        if art not in surfaces:
            image.save(ART/(art+'.png'))
            surfaces[art]=dict(type='cmu3DSurface',id=art,atlasIndex=previous[art] if art in previous else next(free),
                texture=f'/Textures/CMU14/ThreeD/ColonyDiagonals/{art}.png')
        return art
    for proto in PROTOS:
        c=component_map(resolver.resolve(proto))
        s=c['Sprite']
        assert c['IconSmooth']['mode']=='Diagonal'
        rsi=s['sprite']
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        assert all({'name':k,'directions':4} in meta['states'] for k in ('state0','state1'))
        names=['CMU3DDiagonal'+proto+direction for direction in ('South','North','East','West')]
        for d,uid in enumerate(names):
            states={}
            for state in ('state0','state1'):
                sheet=Image.open(folder/(state+'.png')).convert('RGBA')
                x,y=(d%2)*32,(d//2)*32
                image=sheet.crop((x,y,x+32,y+32))
                if proto=='ShuttleWindowDiagonal':
                    sections=Image.new('RGBA',image.size,'white')
                    sections.putalpha(image.getchannel('A').point(lambda a:255 if a==255 else 128 if a else 0))
                    parts=[]
                    verify=Image.new('RGBA',image.size)
                    for l,t,r,b,color in color_blocks(sections):
                        crop=image.crop((l,t,r,b))
                        verify.paste(crop,(l,t))
                        role='frame' if color[3]==255 else 'glass'
                        parts.append(box(f'{role} column {l}.{t}',(l/32-.5,.5-b/32,0),
                            (r/32-.5,.5-t/32,2.75),'#FFFFFF',surface=surface(crop),surfaceAxis='XY'))
                    assert verify.getchannel('A').tobytes()==image.getchannel('A').tobytes()
                else:
                    parts=hull_parts(image,surface(image))
                states[state]=dict(frames=[dict(parts=parts)],delays=[1])
            model=dict(type='cmu3DModel',id=uid,label=proto+' diagonal section',status='draft',sourcePrototypes=[proto] if d==0 else [],
                referencePrototype=proto,referenceRsi=rsi,referenceState='state0',referenceDirection=d,sourceDirections=4,
                sourceSpriteOffset='0, 0',groundOffset='0, 0',sourceSpriteRotates=not s.get('noRot',False),
                useEntityRotation=True,yawOffset=(0,-180,-90,90)[d],directionalModels=names,spriteStates=states,
                parts=deepcopy(states['state0']['frames'][0]['parts']),
                description='A solid diagonal section with the original corner cutout. The live smoothed base layer '
                            'selects the connected or isolated geometry. Height and hidden side colors are inferred.')
            models.append(model)
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(len(models),'directional poses with both native diagonal smoothing states.')


if __name__=='__main__':
    main()
