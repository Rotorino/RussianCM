"""Model single-layer rolling shutters with the exact timing and artwork of their source strips."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from inventory import Resolver, component_map, load_prototypes

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_shutters.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyShutters'


def main():
    ART.mkdir(parents=True,exist_ok=True)
    kinds,_,_=load_prototypes(bm.ROOT,include_art=False)
    resolver=Resolver(kinds['entity'])
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode() for x in re.findall(rb'(?m)^- proto: (\w*(?:Door|door|Shutter)\w*)\s*$',path.read_bytes()))
    occupied,bound,previous=set(),set(),{}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        for row in yaml.load(path.read_text(encoding='utf-8-sig'),Loader=yaml.CSafeLoader):
            if path!=OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    free=iter(i for i in range(8000,10000) if i not in occupied)
    groups=defaultdict(lambda:defaultdict(list))
    for proto in sorted(placed-bound):
        if proto not in kinds['entity']:
            continue
        c=component_map(resolver.resolve(proto))
        s,door=c.get('Sprite',{}),c.get('Door',{})
        rsi=s.get('sprite','')
        layers=s.get('layers',[])
        if '/Shutters/' not in rsi or not door or not layers or layers[0]!=dict(state='closed',map=['enum.DoorVisualLayers.Base']):
            continue
        if len(layers)>1:
            # WeldableVisualizerSystem hides the weld by default. TryDoorParts
            # keeps the native layers whenever the weld becomes visible.
            if (proto not in ('ShuttersNormal','ShuttersWindow') or len(layers)!=2 or
                    layers[1]!=dict(state='welded',map=['enum.WeldableLayers.BaseWelded']) or
                    'Weldable' not in c or c['Weldable'].get('isWelded',False)):
                continue
        if set(s)-{'type','sprite','layers','drawdepth'} or any(door.get(k+'SpriteState',k)!=k for k in ('open','closed','closing','opening')):
            continue
        duration=tuple(door.get(k+'AnimationTime',.8) for k in ('opening','closing'))
        groups[rsi,duration][door.get('state','Closed')].append(proto)
    models,surfaces,credits=[],{},set()
    for (rsi,duration),poses in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        source={s['name']:s for s in meta['states']}
        states=('open','closed','opening','closing')
        if any(source.get(s,{}).get('directions')!=4 for s in states):
            continue
        if any(len(source[s].get('delays',[[1]])[0])!=1 for s in ('open','closed')):
            continue
        if meta['size']!={'x':32,'y':32}:
            continue
        art={}
        for state in states:
            desc=source[state]
            delays=desc.get('delays',[[1]]*4)
            assert all(d==delays[0] for d in delays)
            if state in ('opening','closing') and sum(delays[0])>duration[('opening','closing').index(state)]+1e-6:
                break
            sheet=Image.open(folder/(state+'.png')).convert('RGBA')
            frames=[]
            for frame in range(len(delays[0])):
                offset=32*(frame%(sheet.width//32)),32*(frame//(sheet.width//32))
                image=sheet.crop((*offset,offset[0]+32,offset[1]+32))
                parts=[]
                for start in range(0,32,4):
                    for l,t,r,b,crop in opaque_rects(image.crop((0,start,32,start+4))):
                        uid='CMU3DShutterBand'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
                        if uid not in surfaces:
                            crop.save(ART/(uid+'.png'))
                            surfaces[uid]=dict(type='cmu3DSurface',id=uid,
                                atlasIndex=previous[uid] if uid in previous else next(free),
                                texture=f'/Textures/CMU14/ThreeD/ColonyShutters/{uid}.png')
                        depth=.075 if start%8==0 else .067
                        parts.append(dict(label=f'shutter band {l}.{start+t}',
                            min=f'{l/32-.5}, {-depth}, {(32-start-b)*2.74/32:.7f}',
                            max=f'{r/32-.5}, {depth}, {(32-start-t)*2.74/32:.7f}',
                            color='#FFFFFF',surface=uid,surfaceAxis='XZ'))
                if not parts:
                    break
                frames.append(dict(parts=parts))
            if len(frames)!=len(delays[0]):
                break
            art[state]=dict(frames=frames,delays=delays[0])
        if len(art)!=4:
            continue
        root=next(uid for ids in poses.values() for uid in ids)
        for pose,alt in [('Closed','Open'),('Open','Closed')]:
            state=pose.lower()
            models.append(dict(type='cmu3DModel',id='CMU3DShutter'+root+pose,label=root+' '+state,
                status='draft',sourcePrototypes=poses.get(pose,[]),referencePrototype=root,referenceRsi=rsi,
                referenceState=state,sourceDirections=4,doorState=pose,alternateDoorModel='CMU3DShutter'+root+alt,
                doorAnimationDurations=dict(zip(('opening','closing'),duration)),doorSpriteStates=deepcopy(art),
                parts=deepcopy(art[state]['frames'][0]['parts']),description='Stepped shutter bands follow the '
                    'original south elevation through the native DoorSystem frames and end holds. Reverse skin '
                    'and depth are inferred. See SOURCES_COLONY_SHUTTERS.md.'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    note=bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_SHUTTERS.md'
    note.write_text('# Shutter doors\n\nThe source base layer selects closed, open, opening and '
                    'closing geometry. Strip alpha is retained for each frame. Elapsed hold time comes from the '
                    'Door component. The source south elevation rotates with the modeled door. The five mapped '
                    'ShuttersNormal and ShuttersWindow placements have no saved weld or sprite overrides. '
                    'The live door adapter returns control to the native sprite whenever a weld is visible.\n\n'
                    +'\n\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for m in bm.load_models(OUTPUT):
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(f'{len(models)} shutter poses, {sum(len(m["sourcePrototypes"]) for m in models)} exact prototypes.')


if __name__=='__main__':
    main()
