"""Build source-ordered emissive runes and animated Hunter floor lights from their actual RSI frames."""
from collections import Counter
from copy import deepcopy
import json
import re

import numpy as np
from PIL import Image
import yaml

from architecture_surface_batch import SurfaceBatch
from author_hunter_deck import DIRECTIONS, MARKINGS
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
import build_models as bm
from hunter_deck_order import compare
from inventory import Resolver,component_map,load_prototypes


def phase_models(models,phase):
    return [{**model,'parts':model['spriteStates'][model['referenceState']]['frames'][phase]['parts']}
            if 'spriteStates' in model else model for model in models]


def fit_light_heights(models,bases,textures,resolver,batch):
    by_ref={m['referencePrototype']:m for m in models}
    minimum={ref:np.full((32,32),.002) for ref in by_ref}
    maximum={ref:np.full((32,32),16.) for ref in by_ref}
    shared=[]
    def constrain(lower,upper,a,b,mask,za,zb):
        if upper in by_ref and lower in by_ref:
            shared.append((lower,upper,a,b,mask))
        elif upper in by_ref:
            minimum[upper][b][mask]=np.maximum(minimum[upper][b][mask],za[mask]+.002)
        elif lower in by_ref:
            maximum[lower][a][mask]=np.minimum(maximum[lower][a][mask],zb[mask]-.002)
    for phase in (0, 1):
        compare([*bases,*phase_models(models,phase)],resolver,textures,on_overlap=constrain)
    for _ in range(len(models)):
        changed=False
        for lower,upper,a,b,mask in shared:
            lo=minimum[lower][a][mask]
            hi=minimum[upper][b][mask]
            if np.any(hi<lo+.002):
                minimum[upper][b][mask]=np.maximum(hi,lo+.002)
                changed=True
        if not changed:
            break
    for ref,m in by_ref.items():
        assert np.all(minimum[ref]<=maximum[ref]),ref
        heights=np.round(minimum[ref],6)
        def fit(parts):
            result=[]
            for p in parts:
                lo,hi=bm.vector(p['min']),bm.vector(p['max'])
                left,top=round((lo[0]+.5)*32),round((.5-hi[1])*32)
                src=textures[p['surface']]
                z=heights[top:top+src.height,left:left+src.width]
                for level in np.unique(z):
                    selected=src.copy()
                    selected.putalpha(Image.fromarray(np.where(z==level,np.asarray(src.getchannel('A')),0).astype('uint8')))
                    for l,t,r,b,crop in opaque_rects(selected):
                        art=batch.surface(crop);textures[art]=crop
                        result.append({**p,'surface':art,'label':f'light {l+left}.{t+top}',
                            'min':f'{(l+left)/32-.5}, {.5-(b+top)/32}, {level-.0015:.6f}',
                            'max':f'{(r+left)/32-.5}, {.5-(t+top)/32}, {level:.6f}'})
            assert 0<len(result)<=128,(ref,len(result))
            return result
        m['parts']=fit(m['parts'])
        for pose in m.get('spriteStates',{}).values():
            for frame in pose['frames']:
                frame['parts']=fit(frame['parts'])


def main():
    batch=SurfaceBatch('hunter_lights','HunterDeckLights','CMU3DHunterLightSkin')
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    counts=Counter()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml'):
        for group in re.split(rb'(?m)^- proto: ',path.read_bytes())[1:]:
            raw,_,body=group.partition(b'\n')
            uid=raw.decode().strip()
            if 'HunterRune' in uid or uid=='CMUHunterShipOverlayFloorsLightOnRSouthTintC27e7e':
                counts[uid]+=body.count(b'\n  - uid:')
    models=[]
    for uid in sorted(counts):
        c=component_map(resolver.resolve(uid))
        s=c['Sprite']; layer,=s['layers']
        state,rsi=layer['state'],s['sprite']
        rune=rsi==MARKINGS
        assert 'PointLight' in c and s['enableOverrideDir']
        assert (layer.get('shader')=='unshaded' and s['noRot']) if rune else state=='light_on-r'
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_bytes())
        batch.credit(rsi,meta)
        desc=next(v for v in meta['states'] if v['name']==state)
        d=DIRECTIONS.index(s['overrideDir'])
        dirs=desc.get('directions',1)
        delays=desc.get('delays',[[1]]*dirs)[d]
        assert (dirs,len(delays))==((4,1) if rune else (1,2))
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        tint=layer.get('color','#FFFFFF').upper()
        frames=[]
        for i in range(len(delays)):
            j=d*len(delays)+i
            x,y=j%(sheet.width//32)*32,j//(sheet.width//32)*32
            frame=sheet.crop((x,y,x+32,y+32))
            top=.242 if rune else .003
            parts=[]
            for l,t,r,b,crop in opaque_rects(frame):
                part=box(f'light {l}.{t}',(l/32-.5,.5-b/32,top-.002),
                    (r/32-.5,.5-t/32,top),tint,surface=batch.surface(crop),surfaceAxis='XY')
                if rune:
                    part['unshaded']=True
                parts.append(part)
            frames.append(dict(parts=parts))
        model=dict(type='cmu3DModel',id='CMU3DHunterLight'+uid,status='draft',label=state,
            sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,referenceState=state,
            referenceDirection=d,sourceDirections=dirs,referenceTint=tint,hunterDeckLight=True,
            useEntityRotation=not s['noRot'],groundOffset=s.get('offset','0, 0'),parts=deepcopy(frames[0]['parts']),
            description='Source floor artwork at its pinned facing and offset. The live PointLight owns the surrounding illumination.')
        if not rune:
            model.update(spriteStates={state:dict(frames=frames,delays=delays)},sourceSpriteOffset=model['groundOffset'],sourceSpriteRotates=True)
        models.append(model)
    bases=[]
    for name in ('hunter_deck','hunter_housings'):
        bases.extend(yaml.load((bm.WORLD_SOURCE/f'colony_architecture_{name}.yml').read_bytes(),Loader=yaml.CSafeLoader))
    textures={r['id']:Image.open(bm.resource_file(r['texture'])).convert('RGBA')
              for r in [*bases,*batch.entries.values()] if r['type']=='cmu3DSurface'}
    violations=[]
    fit_light_heights(models,bases,textures,resolver,batch)
    for phase in (0, 1):
        _,stats,_=compare([*bases,*phase_models(models,phase)],resolver,textures,violations=violations)
        print('phase',phase,stats,Counter(v[0] for v in violations).most_common(8),flush=True)
    assert not violations
    batch.write(models)
    print('Hunter light placements',sum(counts.values()),'poses',len(models))


if __name__=='__main__':
    main()
