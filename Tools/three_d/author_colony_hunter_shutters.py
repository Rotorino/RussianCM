"""Build stable fixed-facing poses for the imported Hunter ship shutters."""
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

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_hunter_shutters.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/HunterShutters'


def main():
    ART.mkdir(parents=True,exist_ok=True)
    previous,occupied,bound={},set(),set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data=path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in data and 'Hunter' not in data:
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    slots=iter(i for i in range(9000,10000) if i not in occupied)
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode() for x in re.findall(rb'(?m)^- proto: (CMU\w*(?:Poddoor|Shutter)\w*)\s*$',path.read_bytes()))
    groups=defaultdict(lambda:defaultdict(list))
    for uid in sorted(placed-bound):
        if uid not in kinds['entity']:
            continue
        c=component_map(resolver.resolve(uid))
        s=c.get('Sprite',{})
        door=c.get('Door',{})
        rsi=s.get('sprite','')
        if rsi not in ('CMU14/HunterShip/obj/structures/doors/hybrisashutters.rsi','CMU14/HunterShip/obj/structures/doors/hunter/hunter_shutter.rsi'):
            continue
        closed,opened=door['closedSpriteState'],door['openSpriteState']
        assert s['layers']==[dict(state=closed,map=['enum.DoorVisualLayers.Base'])]
        facing=s.get('overrideDir') if s.get('enableOverrideDir') else None
        groups[rsi,closed,opened,facing][door.get('state','Closed')].append(uid)
    surfaces,models,credits={},[],set()
    for (rsi,closed,opened,facing),poses in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        root='CMU3DHunterShutter'+closed.replace('_','')+(facing or 'Rotating')
        d={'South':0,'North':1,'East':2,'West':3,None:0}[facing]
        for pose,state,alt in [('Closed',closed,'Open'),('Open',opened,'Closed')]:
            assert dict(name=state,directions=4) in meta['states']
            sheet=Image.open(folder/(state+'.png')).convert('RGBA')
            front=sheet.crop((32,0,64,32)) if d==1 else sheet.crop((0,0,32,32))
            edge=sheet.crop((0,32,32,64))
            depth=max(.05,(edge.getbbox()[2]-edge.getbbox()[0])/64) if pose=='Open' else .10
            # Side views of the open shutter measure its mount thickness. The
            # canonical front defines how much of the physical passage is clear.
            depth=min(.16,depth)
            parts=[]
            for y in range(0,32,4):
                for l,t,r,b,crop in opaque_rects(front.crop((0,y,32,y+4))):
                    art='CMU3DHunterShutterSkin'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
                    if art not in surfaces:
                        crop.save(ART/(art+'.png'))
                        surfaces[art]=dict(type='cmu3DSurface',id=art,atlasIndex=previous[art] if art in previous else next(slots),
                            texture=f'/Textures/CMU14/ThreeD/HunterShutters/{art}.png')
                    radius=depth if y%8 else depth+.008
                    parts.append(box(f'band {l}.{t+y}',(l/32-.5,-radius,(32-b-y)*2.7/32),
                                     (r/32-.5,radius,(32-t-y)*2.7/32),'#FFFFFF',surface=art,surfaceAxis='XZ'))
            models.append(dict(type='cmu3DModel',id=root+pose,label=state+' '+(facing or 'rotating'),status='draft',
                sourcePrototypes=poses.get(pose,[]),referencePrototype=next(uid for refs in poses.values() for uid in refs),
                doorState=pose,alternateDoorModel=root+alt,referenceRsi=rsi,referenceState=state,
                referenceDirection=d,sourceDirections=4,useEntityRotation=facing is None,yawOffset=(0,180,90,-90)[d],
                parts=parts,description='Roll-down metal shutter with the imported fixed facing and original band '
                    'cutouts. Stable poses preserve the custom source states. Transitional sprites require the '
                    'custom DoorSystem state names. See SOURCES_HUNTER_SHUTTERS.md.'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    note=bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_HUNTER_SHUTTERS.md'
    note.write_text('# Hunter ship rolling shutters\n\nThe custom open and closed source states select reciprocal '
                    'stable assemblies. The south or north elevations supply the shutter faces. The east elevation '
                    'provides the thickness reference. The custom opening and closing state names fall outside '
                    'the four literal names supported by the live door animation adapter.\n\n'+'\n\n'.join(sorted(credits))+'\n',
                    encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(len(models),'Hunter shutter poses,',sum(len(m['sourcePrototypes']) for m in models),'exact doors.')


if __name__=='__main__':
    main()
