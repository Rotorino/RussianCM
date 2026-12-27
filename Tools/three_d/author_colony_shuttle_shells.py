"""Complete the Osprey shell and imported Mohawk deck assemblies from their original frames."""
import json
import re

from PIL import Image

from architecture_surface_batch import SurfaceBatch
from author_ship_hulls import box,hull_parts
import build_models as bm
from inventory import Resolver,component_map,load_prototypes
from shuttle_panel_order import order_panels


def panels(image,z,thickness,batch):
    # The atlas samples at source pixel density. Split larger aircraft artwork
    # into 32px patches and retain each patch's exact bounds within the full frame.
    w,h=image.size
    projected=Image.new('RGBA',image.size)
    parts=[]
    for y in range(0,h,32):
        for x in range(0,w,32):
            tile=image.crop((x,y,min(w,x+32),min(h,y+32)))
            rect=tile.getbbox()
            if not rect:
                continue
            crop=tile.crop(rect)
            l,t,r,b=rect
            projected.paste(crop,(x+l,y+t))
            parts.append(box(f'skin {x}.{y}',((x+l-w/2)/32,(h/2-y-b)/32,z),
                ((x+r-w/2)/32,(h/2-y-t)/32,z+thickness),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    assert projected.getchannel('A').tobytes()==image.getchannel('A').tobytes()
    black=Image.new('RGBA',image.size,'black')
    assert Image.alpha_composite(black,projected).tobytes()==Image.alpha_composite(black,image).tobytes()
    return parts


def main():
    batch=SurfaceBatch('shuttle_shells','ShuttleShells','CMU3DShuttleShellSkin')
    kinds=load_prototypes(bm.ROOT,include_art=False)[0]['entity']
    resolver=Resolver(kinds)
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(n.decode() for n in re.findall(rb'(?m)^- proto: (CMU(?:Osprey|Mohawk)\w+)',path.read_bytes()))
    models=[]
    for ref in sorted(placed-batch.bound):
        p=resolver.resolve(ref)
        name=p.get('name','')
        osprey=p['_source'].endswith('/osprey_walls.yml')
        if not osprey and (name not in ('outer hull plating','dropship hull plating','raised walkway','walkway panel',
                                        'boarding ramp edging','landing gear hatch') or not ref.startswith('CMUMohawk')):
            continue
        c=component_map(p)
        if 'DropshipWeaponPoint' in c or 'GenericVisualizer' in c:
            continue
        sprite=c['Sprite']
        state=str(sprite.get('state') or sprite['layers'][0]['state'])
        assert sprite.get('layers',[{'state':state}])==[{'state':state}],(ref,sprite)
        rsi=sprite['sprite']
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        batch.credit(rsi,meta)
        desc=next(v for v in meta['states'] if v['name']==state)
        dirs=desc.get('directions',1)
        assert dirs in (1,4) and 'delays' not in desc and not sprite.get('enableOverrideDir'),(ref,desc)
        w,h=meta['size']['x'],meta['size']['y']
        sheet=Image.open(folder/(state+'.png')).convert('RGBA')
        names=['CMU3DShell'+ref+suffix for suffix in ('','North','East','West')[:dirs]]
        for d,uid in enumerate(names):
            x,y=d%(sheet.width//w)*w,d//(sheet.width//w)*h
            frame=sheet.crop((x,y,x+w,y+h))
            if 'CMUBaseOspreyWall' in p['_ancestors']:
                assert w%32==0 and h%32==0 and frame.getbbox()
                parts=[]
                for ty in range(0,h,32):
                    for tx in range(0,w,32):
                        tile=frame.crop((tx,ty,tx+32,ty+32))
                        if not tile.getbbox():
                            continue
                        for part in hull_parts(tile,batch.surface(tile)):
                            for key in ('min','max'):
                                a,b,z=map(float,part[key].split(','))
                                part[key]=f'{a+(tx+16-w/2)/32}, {b+(h/2-ty-16)/32}, {z}'
                            parts.append(part)
                if len(parts)>128:
                    parts=[p for p in parts if not p['label'].startswith('hull shell')]
                    for part in parts:
                        if part['label'].startswith('outer armor lip'):
                            part['min']=part['min'].rsplit(',',1)[0]+', 0'
            else:
                z={'walkway panel':.09,'raised walkway':.12 if 'decal' in state else .095,
                   'boarding ramp edging':.045,'landing gear hatch':.16}.get(name,2.76)
                parts=panels(frame,z,.018,batch)
            assert 0<len(parts)<=128,(ref,len(parts))
            model=dict(type='cmu3DModel',id=uid,label=name or ref,status='draft',sourcePrototypes=[ref] if d==0 else [],
                referencePrototype=ref,referenceRsi=rsi,referenceState=state,sourceDirections=dirs,
                useEntityRotation=not sprite.get('noRot',False),groundOffset=sprite.get('offset','0, 0'),
                parts=parts,description='Original aircraft panel at its source pivot. Vertical relief and hidden hull depth are inferred.')
            if state == 'gear_hatch':
                assert not sprite.get('noRot', False)
                model['rotateGroundOffset'] = True
            if dirs>1:
                model.update(referenceDirection=d,directionalModels=names,yawOffset=(0,-180,-90,90)[d])
            if 'color' in sprite:
                tint=sprite['color'].upper()
                assert all(part.get('color')=='#FFFFFF' and part.get('surface') for part in parts)
                model.update(referenceTint=tint,bakedSpriteTint=tint)
                for part in parts:
                    part['color']=tint
            models.append(model)
    print(dict(order_panels(models,resolver)))
    batch.write(models)
    print(len(models),'aircraft shell and panel poses;',sum(bool(m['sourcePrototypes']) for m in models),'exact roots')


if __name__=='__main__':
    main()
