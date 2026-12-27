"""Build the ranked dry barricade bodies using the four original cardinal silhouettes."""
from copy import deepcopy
from hashlib import sha256
import json

from PIL import Image
import yaml

from architecture_barricade_pose import PROTOTYPES,RSI,dry_acid_placeholder
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
import build_models as bm
from inventory import Resolver,component_map,load_prototypes

OUTPUT=bm.WORLD_SOURCE/'colony_architecture_barricades.yml'
ART=bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyBarricades'


def directional_parts(frames,d,surface,near=-.45,far=-.30,*,body_frames=None,overlay_depth=0):
    # The south/north frames show the elevation; east/west show the top
    # along the run. Model-local south follows the narrow fixture edge.
    elevation=frames[1].transpose(Image.Transpose.FLIP_LEFT_RIGHT) if d==1 else frames[0]
    body = body_frames or frames
    basis = body[1].transpose(Image.Transpose.FLIP_LEFT_RIGHT) if d==1 else body[0]
    bottom=basis.getbbox()[3]
    parts=[]
    for l,t,r,b,crop in opaque_rects(elevation):
        low,high=(near,far) if not overlay_depth else (near-overlay_depth-.002,near-overlay_depth)
        parts.append(box(f'body {l}.{t}',(l/32-.5,low,(bottom-b)*.05),
            (r/32-.5,high,(bottom-t)*.05),'#FFFFFF',surface=surface(crop),surfaceAxis='XZ'))
        if overlay_depth:
            parts.append(box(f'rear {l}.{t}',(l/32-.5,far+overlay_depth,(bottom-b)*.05),
                (r/32-.5,far+overlay_depth+.002,(bottom-t)*.05),'#FFFFFF',surface=surface(crop),surfaceAxis='XZ'))
    if d in (2,3):
        cap=frames[d].transpose(Image.Transpose.ROTATE_270 if d==2 else Image.Transpose.ROTATE_90)
        basis_cap=body[d].transpose(Image.Transpose.ROTATE_270 if d==2 else Image.Transpose.ROTATE_90)
        _,edge,_,end=basis_cap.getbbox()
        columns={x:basis.crop((x,0,x+1,32)).getbbox() for x in range(32)}
        supported=[x for x,col in columns.items() if col]
        projected=Image.new('RGBA',cap.size)
        for x in range(32):
            # The top art includes end lips beyond the front silhouette.
            # Continue the nearest upright's height through that overhang.
            column=columns[min(supported,key=lambda s:abs(s-x))]
            z=(bottom-column[1])*.05+overlay_depth
            for _,t,_,b,crop in opaque_rects(cap.crop((x,0,x+1,32))):
                projected.paste(crop,(x,t))
                parts.append(box(f'cap {x}.{t-edge}',(x/32-.5,far-(far-near)*(b-edge)/(end-edge),z),
                    ((x+1)/32-.5,far-(far-near)*(t-edge)/(end-edge),z+.003),'#FFFFFF',surface=surface(crop),surfaceAxis='XY'))
        assert projected.getchannel('A').tobytes()==cap.getchannel('A').tobytes()
        assert Image.alpha_composite(Image.new('RGBA',cap.size,'black'),projected).tobytes()==Image.alpha_composite(Image.new('RGBA',cap.size,'black'),cap).tobytes()
    assert 0<len(parts)<=128,(d,len(parts))
    return parts


def main():
    occupied,previous,bound=set(),{},set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        for row in yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader):
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
            if path!=OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
    assert bound.isdisjoint(PROTOTYPES)
    slots=iter(i for i in range(14000,20480) if i not in occupied)
    ART.mkdir(parents=True,exist_ok=True)
    models,surfaces=[],{}
    def surface(im):
        uid='CMU3DBarricadeSkin'+sha256(bytes(im.size)+im.tobytes()).hexdigest()[:20]
        if uid not in surfaces:
            im.save(ART/(uid+'.png'))
            surfaces[uid]=dict(type='cmu3DSurface',id=uid,atlasIndex=previous[uid] if uid in previous else next(slots),
                texture=f'/Textures/CMU14/ThreeD/ColonyBarricades/{uid}.png')
        return uid
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    folder=bm.resource_file(RSI)
    meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
    for ref,state in PROTOTYPES.items():
        c=component_map(resolver.resolve(ref))
        sprite=c['Sprite']
        assert sprite['drawdepth']==('SmallObjects' if ref.endswith('Drawdepth') else 'WallTops')
        assert c['RotationDrawDepth']['southDrawDepth']=='OverMobs'
        assert c['Fixtures']['fixtures']['fix1']['shape']['bounds']=='-0.49,-0.45,0.49,-0.3'
        assert {'name':state,'directions':4} in meta['states']
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        frames=[]
        for d in range(4):
            x,y=d%(sheet.width//32)*32,d//(sheet.width//32)*32
            frames.append(sheet.crop((x,y,x+32,y+32)))
        names=['CMU3DColony'+ref+suffix for suffix in ('South','North','East','West')]
        for d,uid in enumerate(names):
            parts=directional_parts(frames,d,surface)
            model=dict(type='cmu3DModel',id=uid,label=ref+' dry barricade',status='draft',
                sourcePrototypes=[ref] if d==0 else [],referencePrototype=ref,referenceRsi=RSI,referenceState=state,
                referenceDirection=d,sourceDirections=4,directionalModels=names,sourceSpriteRotates=True,
                sourceSpriteOffset='0, 0',groundOffset='0, 0',useEntityRotation=True,parts=parts,
                spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                description='Dry body on the original south-edge fixture. The native sprite owns the visible acid '
                            'layer. Elevation height and rail thickness are inferred.')
            assert dry_acid_placeholder(model,sprite['layers'][1],c,{})
            assert not dry_acid_placeholder(model,sprite['layers'][1],c,{'SprayAcided':{}})
            models.append(model)
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text(f"{RSI}: {meta['license']}. {meta['copyright']}\n",encoding='utf-8')
    print(len(models),'directional barricade models;',len(surfaces),'source crops.')


if __name__=='__main__':
    main()
