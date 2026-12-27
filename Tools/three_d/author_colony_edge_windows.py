"""Reconstruct thin edge-mounted panes at their prototype fixture or imported fixed facing."""
from hashlib import sha256
import json

from PIL import Image, ImageColor
import yaml

import build_models as bm
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_edge_windows.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/EdgeWindows'
PROTOS = ('CMWindowStrongReinforcedDirectional','WindowReinforcedDirectional','PlasmaReinforcedWindowDirectional',
          'CMUWindowUltraDirectionalBlue','WindowFrostedDirectional','UraniumReinforcedWindowDirectional')


def main():
    ART.mkdir(parents=True,exist_ok=True)
    previous,occupied={},set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and 'Directional' not in data:
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
            if path!=OUTPUT:
                assert not set(PROTOS).intersection(row.get('sourcePrototypes',[]))
    slots=iter(i for i in range(19700,20480) if i not in occupied)
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    models,surfaces,credits=[],{},set()
    def surface(im):
        uid='CMU3DEdgePane'+sha256(bytes(im.size)+im.tobytes()).hexdigest()[:20]
        if uid not in surfaces:
            im.save(ART/(uid+'.png'))
            surfaces[uid]=dict(type='cmu3DSurface',id=uid,atlasIndex=previous[uid] if uid in previous else next(slots),
                texture=f'/Textures/CMU14/ThreeD/EdgeWindows/{uid}.png')
        return uid
    for uid in PROTOS:
        c=component_map(resolver.resolve(uid))
        s=c['Sprite']
        rsi=s['sprite']
        src=(s.get('layers') or [s])[0]
        state=src['state']
        meta=json.loads((bm.resource_file(rsi)/'meta.json').read_text(encoding='utf-8-sig'))
        desc=next(m for m in meta['states'] if m['name']==state)
        assert 'delays' not in desc
        directions=desc.get('directions',1)
        sheet=Image.open(bm.resource_file(rsi)/(state+'.png')).convert('RGBA')
        front=sheet.crop((0,0,32,32))
        l,t,r,b=front.getbbox()
        assert l==0 and r==32 and b==32
        assert 'IconSmooth' not in c and not s.get('enableOverrideDir',False)
        left,near,right,far=map(float,c['Fixtures']['fixtures']['fix1']['shape']['bounds'].split(','))
        assert -0.51<=near<far<=-.25
        sprite_tint=s.get('color','#FFFFFF')
        layer_tint=src.get('color','#FFFFFF') if src is not s else '#FFFFFF'
        rgb=tuple(round(a*b/255) for a,b in zip(ImageColor.getrgb(sprite_tint),ImageColor.getrgb(layer_tint)))
        tint='#%02X%02X%02X'%rgb
        # The thin SS14 sprite gives the plan view of the cap. Its colors
        # supply the translucent sheet below. The CM sprite supplies a real elevation.
        parts=[]
        if directions==1:
            top=front.crop((0,t,32,b))
            parts.append(box('source sill',(-.5,near,0),(.5,far,.15),tint,surface=surface(top),surfaceAxis='XY'))
            hue=max(top.getcolors(1024),key=lambda c:c[0] if c[1][3] else -1)[1]
            pane='#%02X%02X%02X70'%tuple(round(a*b/255) for a,b in zip(hue,rgb))
            middle=(near+far)/2
            parts.append(box('glass sheet',(-.49,middle-.017,.15),(.49,middle+.017,2.25),pane))
            parts.append(box('upper channel',(-.5,near,2.25),(.5,far,2.31),tint,surface=surface(top),surfaceAxis='XY'))
        else:
            assert directions==4
            for y0,y1,z0,z1,channel in [(t,28,.22,2.42,False),(28,32,0,.22,True)]:
                crop=front.crop((0,y0,32,y1))
                middle=(near+far)/2
                depth=(far-near)/2 if channel else .028
                parts.append(box('sill' if channel else 'source glazing',(-.5,middle-depth,z0),
                                 (.5,middle+depth,z1),tint if channel else tint+'A0',
                                 surface=surface(crop),surfaceAxis='XZ'))
        model=dict(type='cmu3DModel',id='CMU3DEdge'+uid,label=uid+' edge pane',status='draft',sourcePrototypes=[uid],
                   referencePrototype=uid,referenceRsi=rsi,referenceState=state,sourceDirections=directions,
                   referenceTint=tint,bakedSpriteTint=sprite_tint,useEntityRotation=True,parts=parts,
                   description='Thin pane and sill follow the mounted edge. The original south face or cap supplies '
                               'the material. Height, frontal opacity and hidden surfaces are inferred.')
        models.append(model)
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4]==b'glTF'
    print(len(models),'edge window models,',len(surfaces),'source surfaces.')


if __name__=='__main__':
    main()
