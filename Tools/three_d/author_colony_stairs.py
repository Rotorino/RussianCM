"""Build the placed decorative stair treads from all their directional reference frames."""
from hashlib import sha256
import json
import re

from PIL import Image, ImageColor
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from inventory import Resolver, component_map, load_prototypes
from multiz import STORY_HEIGHT, curve_height

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_stairs.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyStairs'


def main():
    kinds,_,_ = load_prototypes(bm.ROOT,include_art=False)
    resolver = Resolver(kinds['entity'])
    placed = set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode() for x in re.findall(rb'(?m)^- proto: (\w*Stair\w*)\s*$',path.read_bytes()))
    occupied, bound, previous = set(), set(), {}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        data = path.read_text(encoding='utf-8-sig')
        if 'Stair' not in data and 'atlasIndex:' not in data:
            continue
        for row in yaml.load(data,Loader=yaml.CSafeLoader):
            if path != OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
    free = iter(i for i in range(10000,12000) if i not in occupied)
    models, surfaces, credits = [], {}, set()
    ART.mkdir(parents=True,exist_ok=True)
    for proto in sorted(placed-bound):
        if proto not in kinds['entity']:
            continue
        entity=resolver.resolve(proto)
        rune=proto.startswith('CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsBorderStair')
        hunter_stair=proto.startswith('CMUHunterShipObjStructureStairs')
        pinned=rune or hunter_stair
        loose_ramp = proto in ('CMUMultiZStairsAlmayerTop', 'CMUMultiZStairsFlight')
        if not pinned and not loose_ramp and not {'Stairs','RMCStairs'}.intersection(entity['_ancestors']):
            continue
        c=component_map(entity)
        if 'CMUZLevelHighGround' in c and not loose_ramp:
            continue
        s=c['Sprite']
        rsi,state=s.get('sprite'),s.get('state')
        if pinned:
            assert len(s['layers'])==1 and s['noRot'] and s['enableOverrideDir']
            state=s['layers'][0]['state']
        if not rsi or not state or s.get('layers') and not pinned:
            continue
        ox,oy=map(float,s.get('offset','0,0').split(','))
        tint=s.get('color','#FFFFFF')
        if hunter_stair:
            assert tint.upper()=='#FFFFFF'
            tint=s['layers'][0].get('color','#FFFFFF')
        multipliers=ImageColor.getrgb(tint)
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        desc=next(x for x in meta['states'] if x['name']==state)
        directions=desc.get('directions',1)
        if directions not in ((1,4,8) if pinned else (1,4)) or 'delays' in desc or meta['size']!={'x':32,'y':32}:
            continue
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        names=['CMU3DColony'+proto+end for end in ('','North','East','West')[:directions]]
        for d,uid in enumerate(names):
            if pinned and d!=('South','North','East','West').index(s['overrideDir']):
                continue
            cols=sheet.width//32
            x,y=32*(d%cols),32*(d//cols)
            frame=sheet.crop((x,y,x+32,y+32))
            assert frame.getbbox()
            parts=[]
            for row in range(4):
                for col in range(4):
                    west,north=((3-col,3-row),(col,row),(row,3-col),(3-row,col))[d]
                    step=min(west,north) if 'corner' in state.lower() else north
                    tile=frame.crop((8*col,8*row,8*col+8,8*row+8))
                    for l,t,r,b,crop in opaque_rects(tile):
                        surface='CMU3DStairTread'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
                        if surface not in surfaces:
                            crop.save(ART/(surface+'.png'))
                            surfaces[surface]=dict(type='cmu3DSurface',id=surface,
                                atlasIndex=previous[surface] if surface in previous else next(free),
                                texture=f'/Textures/CMU14/ThreeD/ColonyStairs/{surface}.png')
                        dx,dy=((ox,oy),(-ox,-oy),(-oy,ox),(oy,-ox))[d]
                        left,right=dx+(8*col+l)/32-.5,dx+(8*col+r)/32-.5
                        near,far=dy+.5-(8*row+b)/32,dy+.5-(8*row+t)/32
                        z=(step+1)*.13
                        if loose_ramp:
                            # Native fitted stairs take priority whenever the grid admits the flight.
                            # The source curve's first sample is at the north end of its south pose.
                            z=STORY_HEIGHT*curve_height(c['CMUZLevelHighGround']['heightCurve'],(3-north)/4)
                        if rune:
                            z=.025
                        rgb=tuple(round(v*k/255) for v,k in zip(max(crop.getcolors(64),key=lambda item:item[0])[1][:3], multipliers))
                        parts.append(dict(label=f'riser {col}.{row}.{l}.{t}',min=f'{left},{near},0',
                            max=f'{right},{far},{z-.012:.3f}',color='#%02X%02X%02X'%rgb))
                        parts.append(dict(label=f'tread {col}.{row}.{l}.{t}',min=f'{left},{near},{z-.012:.3f}',
                            max=f'{right},{far},{z:.3f}',color=tint,surface=surface,surfaceAxis='XY'))
            model=dict(type='cmu3DModel',id=uid,label=proto+' stair',status='draft',
                       sourcePrototypes=[proto] if d==0 or pinned else [],referencePrototype=proto,
                       referenceRsi=rsi,referenceState=state,sourceDirections=directions,
                       useEntityRotation=not s.get('noRot',False),parts=parts,
                       description='Original tread surfaces on a four-step rise. Corners turn across the diagonal. '
                                   'Height follows the adjacent decorative stair assembly.')
            if tint.upper()!='#FFFFFF':
                model.update(referenceTint=tint)
                if not hunter_stair:
                    model['bakedSpriteTint']=tint
            if loose_ramp:
                model['description']='Directional ramp art on the source height curve for the loose stair. Anchored grid flights use the native fitted stair.'
            if rune:
                model.update(referenceDirection=d,useEntityRotation=False,
                             description='Low rune trim on the stair border. Its pinned source direction and cut '
                                         'edges are preserved. The 0.025-tile relief is inferred.')
            elif hunter_stair:
                model.update(referenceDirection=d,useEntityRotation=False)
            elif directions==4:
                model.update(directionalModels=names,referenceDirection=d,yawOffset=(0,-180,-90,90)[d])
            models.append(model)
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n'.join(sorted(credits))+'\n',encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4]==b'glTF'
    print(f'{len(models)} decorative stair poses, {len(surfaces)} source tread crops.')


if __name__=='__main__':
    main()
