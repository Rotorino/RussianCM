"""Author layered airlocks from the complete source RSI, including overlays and flick frames."""
from collections import defaultdict
from copy import deepcopy
import argparse
import json
import re

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_ship_hulls import box
from inventory import Resolver,component_map,load_prototypes

RSIS={'rusted_white_door.rsi','rusted_door.rsi','secure_door.rsi'}
DIRECTIONS=('South','North','East','West')
INVERSE=(None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_90)

def leaf_part(batch, state, art, rect, basis):
    w,h = art.size
    l,t,r,b = rect
    start,top,end,bottom = basis
    texture = art.crop(rect)
    if bottom-top > end-start:
        center = ((start+end)/2-w/2)/32
        low = (center-.065,(h/2-b)/32,(l-start)*2.72/32)
        high = (center+.065,(h/2-t)/32,(r-start)*2.72/32)
        return box(state,low,high,'#FFFFFF',surface=batch.surface(texture.transpose(Image.Transpose.ROTATE_90)),surfaceAxis='YZ')
    center = (h/2-(top+bottom)/2)/32
    return box(state,((l-w/2)/32,center-.065,(bottom-b)*2.72/32),
               ((r-w/2)/32,center+.065,(bottom-t)*2.72/32),'#FFFFFF',
               surface=batch.surface(texture),surfaceAxis='XZ')


def placed_doors():
    placed=set()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(v.decode() for v in re.findall(rb'(?m)^- proto: (\w*(?:Airlock|Door|Firelock|Mohawk|CrewHatch)\w*)\s*$',path.read_bytes()))
    return placed


def main(family,resolver,placed):
    suffix = '' if family=='initial' else '_'+family
    title = '' if family=='initial' else family.title()
    batch=SurfaceBatch('layered_airlocks'+suffix,'LayeredAirlocks'+title,'CMU3DAirlockSkin'+title)
    groups=defaultdict(list)
    for ref in sorted(placed-batch.bound):
        if ref not in resolver.prototypes:
            continue
        if family!='shuttle' and not re.search('Airlock|Door|Firelock',ref):
            continue
        c=component_map(resolver.resolve(ref));sprite=c.get('Sprite',{});rsi=sprite.get('sprite','')
        # CMU14 - keep the Charon artwork in its own reproducible atlas batch.
        if rsi.startswith('CMU14/Structures/CharonsCrucible/') != (family=='charon'):
            continue
        name=rsi.rsplit('/',1)[-1]
        firelock = ref == 'CMUFirelock'
        if (family=='firelock') != firelock or not (firelock or 'Airlock' in c) or not rsi or (family=='initial') != (name in RSIS):
            continue
        if family!='initial' and (family=='hunter') != (name=='hunter_door.rsi'):
            continue
        pinned=sprite.get('overrideDir') if sprite.get('enableOverrideDir') else None
        if pinned not in (None,*DIRECTIONS) or bool(sprite.get('noRot')) != bool(pinned):
            continue
        if set(sprite)-{'type','sprite','layers','snapCardinals','drawdepth','overrideDir','enableOverrideDir','noRot','offset'} or sprite.get('snapCardinals'):
            continue
        layers=sprite['layers'];door=c['Door']
        if any(set(l)-{'state','map','shader','visible','sprite'} or l.get('shader') not in (None,'unshaded') for l in layers):
            continue
        external={l['sprite'] for l in layers if l.get('sprite') and l['sprite']!=rsi}
        if external and (not (firelock or family=='shuttle') or len(external)!=1):
            continue
        if layers[0].get('map')!=['enum.DoorVisualLayers.Base'] or door.get('state','Closed') not in ('Closed','Open'):
            continue
        if any(len(l.get('map',[]))!=1 or l['map'][0] not in {
                'enum.DoorVisualLayers.Base','enum.DoorVisualLayers.BaseUnlit','enum.WeldableLayers.BaseWelded',
                'enum.DoorVisualLayers.BaseBolted','enum.DoorVisualLayers.BaseEmergencyAccess',
                'enum.WiresVisualLayers.MaintenancePanel','enum.FirelockVisualLayersPressure.Base',
                'enum.FirelockVisualLayersTemperature.Base'} for l in layers):
            continue
        groups[rsi,door.get('closedSpriteState','closed'),door.get('openSpriteState','open'),pinned,sprite.get('offset','0, 0')].append(ref)
    models=[]
    for (rsi,closed,opened,pinned,offset),refs in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_bytes());batch.credit(rsi,meta)
        w,h=meta['size']['x'],meta['size']['y']
        sources={s['name']:s for s in meta['states']}
        wide = family=='wide' or (family=='charon' and w==64)
        firelock=family=='firelock'
        if not {closed,opened}<=sources.keys():
            continue
        directions=sources[closed].get('directions',1)
        if sources[opened].get('directions',1)!=directions:
            continue
        if family=='shuttle':
            if (w,h) not in ((96,32),(32,64),(32,32)) or directions not in (1,4):
                continue
        elif (wide and not (w==h and w in (64,96)) or not wide and (w,h)!=(32,32)
              or directions!=(1 if firelock else 4)):
            continue
        selected=defaultdict(set)
        external_rsi=None
        for ref in refs:
            components=component_map(resolver.resolve(ref))
            for layer in components['Sprite']['layers']:
                key=layer['state']
                if layer.get('sprite',rsi)!=rsi:
                    external_rsi=layer['sprite']
                    key='external/'+key
                selected[key].add(layer.get('shader')=='unshaded')
            for state in ('open','closed','opening','closing'):
                selected[components['Door'].get(state+'SpriteState',state)].add(False)
            air=components.get('Airlock',{})
            for state in ('open','closed','opening','closing','deny'):
                selected[air.get(state+'SpriteState',state+'_unlit')].add(
                    any(l.get('shader')=='unshaded' and l['map']==['enum.DoorVisualLayers.BaseUnlit'] for l in components['Sprite']['layers']))
            for state in ('open','opening','closing'):
                selected[air.get(state+'PanelSpriteState','panel_'+state)].add(False)
        streams=[(s,folder,'',None) for s in meta['states']
                 if family in ('initial','hunter','charon') or s['name'] in selected]
        if external_rsi:
            external_folder=bm.resource_file(external_rsi)
            external_meta=json.loads((external_folder/'meta.json').read_bytes())
            batch.credit(external_rsi,external_meta)
            assert external_meta['size']==meta['size']
            for source in external_meta['states']:
                if 'external/'+source['name'] in selected:
                    assert source.get('directions',1)==4
                    streams.extend((source,external_folder,'external/',i) for i in range(4))
        base='CMU3DLayered'+refs[0]
        names={p:[base+p+suffix for suffix in DIRECTIONS] for p in ('Open','Closed')}
        for d in ([0] if directions==1 else [DIRECTIONS.index(pinned)] if pinned else range(4)):
            states={}
            sheet=Image.open(folder/(closed+'.png')).convert('RGBA')
            delays=sources[closed].get('delays',[[1]]*4)
            j=sum(map(len,delays[:d]));x,y=w*(j%(sheet.width//w)),h*(j//(sheet.width//w))
            basis_image=sheet.crop((x,y,x+w,y+h))
            basis=(basis_image.transpose(INVERSE[d]) if d else basis_image).getbbox() if (w,h)!=(32,32) else (0,0,32,32)
            for source,source_folder,prefix,external_direction in streams:
                state=source['name'];dirs=source.get('directions',1)
                key=prefix+state if external_direction is None else f'{prefix}{external_direction}/{state}'
                assert dirs in (1,4)
                facing=d if external_direction is None else external_direction
                direction=facing if dirs==4 else 0
                delays=source.get('delays',[[1]]*dirs)
                sheet=Image.open(source_folder/(state+'.png')).convert('RGBA')
                frames=[]
                for frame in range(len(delays[direction])):
                    j=sum(map(len,delays[:direction]))+frame
                    x,y=w*(j%(sheet.width//w)),h*(j//(sheet.width//w))
                    art=sheet.crop((x,y,x+w,y+h))
                    if facing and (dirs == 4 or pinned):
                        art=art.transpose(INVERSE[facing])
                    rect=art.getbbox();parts=[]
                    if rect:
                        part=leaf_part(batch,key,art,rect,basis)
                        if selected[prefix+state]=={True}:
                            part['unshaded']=True
                        parts.append(part)
                    frames.append(dict(parts=parts))
                states[key]=dict(frames=frames,delays=delays[direction])
            for pose,other,state in [('Closed','Open',closed),('Open','Closed',opened)]:
                parts=states[state]['frames'][0]['parts']
                assert parts
                models.append(dict(type='cmu3DModel',id=names[pose][d],label=refs[0]+' '+pose,status='draft',
                    referencePrototype=refs[0],sourcePrototypes=refs if pose=='Closed' and (pinned or d==0) else [],referenceRsi=rsi,
                    referenceState=state,sourceDirections=directions,referenceDirection=d,useEntityRotation=True,
                    directionalModels=[] if pinned or directions==1 else names[pose],doorState=pose,alternateDoorModel=names[other][d],
                    pinnedAirlock=bool(pinned),groundOffset=offset,rotateGroundOffset=not pinned and any(float(value) for value in offset.split(',')),
                    airlockLayers=deepcopy(states),parts=deepcopy(parts),
                    description='Original directional base and overlay frames on the door leaf. Height, depth and reverse view are inferred.'))
                if external_rsi:
                    models[-1]['airlockOverlayRsi']=external_rsi
    batch.write(models)
    print(len(models),'directional poses;',sum(len(m['sourcePrototypes']) for m in models),'placed bindings;',list(groups))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    families=('initial','hunter','standard','wide','firelock','shuttle','charon')
    parser.add_argument('--family',choices=(*families,'all'),default='initial')
    family=parser.parse_args().family
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    placed=placed_doors()
    for name in families if family=='all' else (family,):
        main(name,resolver,placed)
