"""Build individual full-tile wall panels and the animated Almayer decoration."""
from copy import deepcopy
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_panel_walls.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/WallPanels'


def main():
    ART.mkdir(parents=True,exist_ok=True)
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode() for x in re.findall(rb'(?m)^- proto: ((?:CMUBosenmoriExactdf2a37dfbaeeef0a|RMCWall(?:Gold|AlmayerDeco1|Elevator\w*|ContainmentConnect\d+|ContainmentWindow2?)))\s*$',path.read_bytes()))
    previous,occupied,bound={},set(),set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and 'RMCWall' not in data:
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
            if path!=OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
    free=iter(i for i in range(17000,18000) if i not in occupied)
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    models,surfaces,credits=[],{},set()
    def surface(im):
        uid='CMU3DWallPanelSkin'+sha256(bytes(im.size)+im.tobytes()).hexdigest()[:20]
        if uid not in surfaces:
            im.save(ART/(uid+'.png'))
            surfaces[uid]=dict(type='cmu3DSurface',id=uid,atlasIndex=previous[uid] if uid in previous else next(free),
                texture=f'/Textures/CMU14/ThreeD/WallPanels/{uid}.png')
        return uid
    for uid in sorted(placed-bound):
        c=component_map(resolver.resolve(uid))
        s=c['Sprite']
        if c.get('IconSmooth',{}).get('mode','NoSprite')!='NoSprite' or 'layers' in s:
            continue
        rsi,state=s['sprite'],s['state']
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        desc=next(x for x in meta['states'] if x['name']==state)
        directions=desc.get('directions',1)
        if directions not in (1,4):
            continue
        delays=desc.get('delays',[[1]])[0]
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        names=['CMU3DPanel'+uid+ending for ending in ('','North','East','West')[:directions]]
        for direction in range(directions):
            frames=[]
            start=sum(len(d) for d in desc.get('delays',[[1]]*directions)[:direction])
            for i in range(start,start+len(delays)):
                x,y=32*(i%(sheet.width//32)),32*(i//(sheet.width//32))
                im=sheet.crop((x,y,x+32,y+32))
                assert im.getchannel('A').getextrema()==(255,255)
                parts=[box('crown',(-.5,-.5,2.75),(.5,.5,2.79),'#FFFFFF',surface=surface(im),surfaceAxis='XY')]
                for name,top,bottom,z0,z1,rad in [('foot',27,32,0,.24,.5),('field',11,27,.24,2.34,.485),('head',6,11,2.34,2.75,.5)]:
                    strip=im.crop((0,top,32,bottom))
                    art=surface(strip)
                    inner=rad-.01
                    color='#%02X%02X%02X'%max(strip.getcolors(1024))[1][:3]
                    parts.append(box(name+' backing',(-inner,-inner,z0),(inner,inner,z1),color))
                    for side,l,r,axis in [('south',(-rad,-rad),(rad,-inner),'XZ'),('north',(-rad,inner),(rad,rad),'XZ'),
                        ('east',(inner,-inner),(rad,inner),'YZ'),('west',(-rad,-inner),(-inner,inner),'YZ')]:
                        parts.append(box(side+' '+name,(*l,z0),(*r,z1),'#FFFFFF',surface=art,surfaceAxis=axis))
                frames.append(dict(parts=parts))
            model=dict(type='cmu3DModel',id=names[direction],label=uid+' wall panel',status='draft',
                       sourcePrototypes=[uid] if direction==0 else [],referencePrototype=uid,referenceRsi=rsi,referenceState=state,
                       parts=deepcopy(frames[0]['parts']),description='Original full crown, with recessed face course '
                       'and raised head and foot. Source frame delays are retained for animated panels. Height inferred.')
            if len(delays)>1:
                model.update(sourceDirections=1,placement='floor',groundOffset='0, 0',sourceSpriteOffset='0, 0',
                             sourceSpriteRotates=True,useEntityRotation=True,spriteStates={state:dict(frames=frames,delays=delays)})
            if directions==4:
                model.update(sourceDirections=4,referenceDirection=direction,directionalModels=names,
                             useEntityRotation=True,yawOffset=(0,-180,-90,90)[direction])
            else:
                model['useEntityRotation']=not s.get('noRot',False)
            models.append(model)
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4]==b'glTF'
    print(len(models),'individual wall panels,',len(surfaces),'source crops.')


if __name__=='__main__':
    main()
