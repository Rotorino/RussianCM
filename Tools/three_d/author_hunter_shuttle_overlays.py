"""Build the unlit deck overlays placed directly on the two Hunter support shuttles."""
import json
import re

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_hunter_deck import DIRECTIONS,FLOORS,footprints
from author_ship_hulls import box
from hunter_deck_order import compare,order_models
from inventory import Resolver,component_map,load_prototypes


def main():
    batch=SurfaceBatch('hunter_shuttle_overlays','HunterShuttleDeck','CMU3DHunterShuttleSkin')
    root=bm.ROOT/'Content.CMU/Resources/Maps'
    maps=sorted(p for p in root.rglob('*.yml') if p.name in ('hunter_shuttle.yml','mcaste_shuttle.yml'))
    refs=set()
    for path in maps:
        refs.update(v.decode() for v in re.findall(rb'(?m)^- proto: (CMUYautjaStructureHunterFloors\w+)',path.read_bytes()))
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    folder=bm.resource_file(FLOORS)
    meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
    batch.credit(FLOORS,meta)
    models=[]
    for ref in sorted(refs-batch.bound):
        c=component_map(resolver.resolve(ref))
        s=c['Sprite']
        state=s['layers'][0]['state']
        assert s['sprite']==FLOORS and s['noRot'] and s['layers']==[{'state':state}]
        assert not {'PointLight','Appearance','IconSmooth'}.intersection(c)
        desc=next(v for v in meta['states'] if v['name']==state)
        assert 'delays' not in desc
        directions=desc.get('directions',1)
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        pinned=s.get('enableOverrideDir',False)
        names=['CMU3DShuttleDeck'+ref+k for k in DIRECTIONS[:directions]]
        for d,uid in enumerate(names):
            if pinned and directions>1 and DIRECTIONS[d]!=s['overrideDir']:
                continue
            x,y=d%(sheet.width//32)*32,d//(sheet.width//32)*32
            image=sheet.crop((x,y,x+32,y+32))
            height=.035 if 'grate' in state or 'grille' in state else .012
            parts=[]
            check=Image.new('RGBA',(32,32))
            for l,t,r,b,crop,base,top in footprints(image):
                parts.append(box(f'panel {l}.{t}',(l/32-.5,.5-b/32,height*base),
                    (r/32-.5,.5-t/32,height*top),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
                check.paste(crop,(l,t))
            assert check.getchannel('A').tobytes()==image.getchannel('A').tobytes()
            model=dict(type='cmu3DModel',id=uid,label=state,status='draft',sourcePrototypes=[ref] if pinned or d==0 else [],
                referencePrototype=ref,referenceRsi=FLOORS,referenceState=state,sourceDirections=directions,
                referenceDirection=d,useEntityRotation=False,groundOffset='0, 0',parts=parts,
                description='Original deck artwork on the ship grid. Grate openings follow the source alpha.')
            if not pinned and directions>1:
                model.update(directionalModels=names,yawOffset=(0,-180,-90,90)[d])
            models.append(model)
    textures={uid:Image.open(batch.folder/(uid+'.png')).convert('RGBA') for uid in batch.entries}
    # Simulated saved placements have no yaw or sprite overrides; the non-bound
    # alternate directions stay available to the native direction resolver.
    roots=order_models([m for m in models if m['sourcePrototypes']],resolver,textures,batch.surface,maps)
    lookup={m['id']:m for m in roots}
    ordered=[lookup.get(m['id'],m) for m in models]
    _,stats,_=compare(ordered,resolver,textures,map_paths=maps)
    assert not stats['incorrect centered'] and not stats['incorrect offset'],stats
    batch.write(ordered)
    print(len(models),'shuttle deck poses;',dict(stats))


if __name__=='__main__':
    main()
