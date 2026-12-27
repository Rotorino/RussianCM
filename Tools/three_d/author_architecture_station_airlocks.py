"""Compose station doors whose lighting, electrical sparks and panels use independent RSIs."""
from collections import defaultdict
from copy import deepcopy
import argparse
import json
from PIL import Image
import yaml
import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_architecture_layered_airlocks import DIRECTIONS, INVERSE, leaf_part
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver,component_map,load_prototypes


REFS=('BlastDoor','Airlock','AirlockFreezer','AirlockSalvage','AirlockScienceGlass','AirlockChapelGlassLocked',
      'AirlockCommandGlass','AirlockHydroponicsGlass','AirlockMedical','AirlockMedicalLocked','HighSecCommandLocked','WindoorUranium')


def main(family):
    hunter_shuttle = family == 'hunter-shuttle'
    cockpit = family == 'alamo-cockpit'
    docking = family == 'docking'
    if hunter_shuttle:
        references = ('CMUYautjaHunterShuttleAirlock', 'CMUYautjaHunterShuttleInteriorAirlock')
        batch = SurfaceBatch('hunter_shuttle_doors','HunterShuttleDoorArt','CMU3DHunterShuttleDoorSkin')
    elif cockpit:
        references = ('CMAlamoCockpit',)
        batch = SurfaceBatch('alamo_cockpit','AlamoCockpitArt','CMU3DAlamoCockpitSkin')
    elif docking:
        references = ('AirlockGlassShuttle',)
        batch = SurfaceBatch('glass_docking_doors','GlassDockingDoorArt','CMU3DGlassDockingDoorSkin')
    else:
        references = REFS
        batch = SurfaceBatch('station_airlocks','StationAirlockArt','CMU3DStationAirlockSkin')
    old_order = {}
    if batch.output.exists():
        old_order = {m['id']: list(m['airlockLayers']) for m in yaml.load(batch.output.read_bytes(), Loader=yaml.CSafeLoader)
                     if m['type'] == 'cmu3DModel'}
    resolver=Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    groups=defaultdict(list)
    sources={}
    for ref in references:
        c=component_map(resolver.resolve(ref));s=c['Sprite']
        assert not s.get('snapCardinals') and not s.get('noRot') and not s.get('offset')
        assert bool(s.get('enableOverrideDir')) == hunter_shuttle
        if hunter_shuttle:
            assert s.get('overrideDir', 'East') == 'East'
        data=(s,c['Door'],c.get('Airlock',{}))
        key=json.dumps(data,sort_keys=True,default=str)
        groups[key].append(ref);sources[key]=data
    models=[]
    for key,refs in groups.items():
        sprite,door,air=sources[key];rsi=sprite['sprite']
        wanted=defaultdict(lambda:defaultdict(set))
        base='enum.DoorVisualLayers.Base'
        for l in sprite['layers']:
            if docking and l == {'state':'docking-clamp','offset':'0, -1'}:
                continue
            role,=l['map'];src=l.get('sprite',rsi);unlit=l.get('shader')=='unshaded';states={l['state']}
            if role==base:
                states.update(door.get(p+'SpriteState',p) for p in ('closed','open','opening','closing'))
            elif role=='enum.DoorVisualLayers.BaseUnlit':
                states.update(air.get(p+'SpriteState',p+'_unlit') for p in ('closed','open','opening','closing','deny'))
            elif role=='enum.WiresVisualLayers.MaintenancePanel' and air.get('animatePanel',True):
                states.update(air.get(p+'PanelSpriteState','panel_'+p) for p in ('open','opening','closing'))
            elif role=='enum.DoorVisualLayers.BaseEmagging':
                states.add(door.get('emaggingSpriteState','sparks'))
            for state in sorted(states):
                wanted[src][state].add(unlit)
        sources_by_rsi={}
        for src in wanted:
            folder=bm.resource_file(src);meta=json.loads((folder/'meta.json').read_bytes())
            assert meta['size']=={'x':32,'y':32}
            sources_by_rsi[src]={s['name']:s for s in meta['states']}
            batch.credit(src,meta)
        closed,opened=[door.get(p+'SpriteState',p) for p in ('closed','open')]
        directions=sources_by_rsi[rsi][closed].get('directions',1)
        open_dirs=sources_by_rsi[rsi][opened].get('directions',1)
        assert (directions,open_dirs)==(4,1) if cockpit else directions==open_dirs
        names={p:['CMU3DStationDoor'+refs[0]+p+d for d in DIRECTIONS[:directions]] for p in ('Open','Closed')}
        for d in ([2] if hunter_shuttle else [0] if cockpit else range(directions)):
            states={}
            clamp=[]
            if docking:
                assert sprite['layers'][0] == {'state':'docking-clamp','offset':'0, -1'}
                sheet=Image.open(bm.resource_file(rsi)/'docking-clamp.png').convert('RGBA')
                x,y=d%(sheet.width//32)*32,d//(sheet.width//32)*32
                art=sheet.crop((x,y,x+32,y+32))
                if d:
                    art=art.transpose(INVERSE[d])
                for l,t,r,b,crop in opaque_rects(art):
                    clamp.append(box(f'docking clamp {l}.{t}',(l/32-.5,-.5-b/32,.04),
                                     (r/32-.5,-.5-t/32,.12),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
            for src,selection in wanted.items():
                for state,shaders in selection.items():
                    if state not in sources_by_rsi[src]:
                        continue
                    desc=sources_by_rsi[src][state];dirs=desc.get('directions',1)
                    assert dirs in (1,4)
                    times=desc.get('delays',[[1]]*dirs)
                    sheet=Image.open(bm.resource_file(src)/(state+'.png')).convert('RGBA')
                    rotating_spark = hunter_shuttle and dirs == 1
                    for facing in (range(4) if rotating_spark else range(dirs) if src!=rsi or cockpit else [d if dirs==4 else 0]):
                        label=state if src==rsi else f'{src}/{facing}/{state}'
                        if cockpit and facing and src==rsi:
                            label=f'{rsi}/{facing}/{state}'
                        frames=[]
                        source_direction = 0 if dirs == 1 else facing
                        for i in range(len(times[source_direction])):
                            idx=sum(map(len,times[:source_direction]))+i
                            x,y=(idx%(sheet.width//32))*32,(idx//(sheet.width//32))*32
                            art=sheet.crop((x,y,x+32,y+32))
                            if rotating_spark:
                                if facing:
                                    art=art.transpose((None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_90,Image.Transpose.ROTATE_270)[facing])
                                art=art.transpose(INVERSE[d])
                            elif facing:art=art.transpose(INVERSE[facing])
                            rect=art.getbbox();parts=[]
                            if rect:
                                p=leaf_part(batch,label,art,rect,(0,0,32,32))
                                if shaders=={True}:p['unshaded']=True
                                parts.append(p)
                            if clamp and src==rsi and state in {door.get(p+'SpriteState',p) for p in ('closed','open','opening','closing')}:
                                parts.extend(deepcopy(clamp))
                            frames.append({'parts':parts})
                        states[label]=dict(frames=frames,delays=times[source_direction])
            for pose,other,state in [('Closed','Open',closed),('Open','Closed',opened)]:
                # Keep existing animation indices stable when extending a published source family.
                keys = [k for k in old_order.get(names[pose][d], ()) if k in states]
                ordered = {k:states[k] for k in [*keys, *sorted(states.keys()-set(keys))]}
                models.append(dict(type='cmu3DModel',id=names[pose][d],label=refs[0]+' '+pose,status='draft',
                    referencePrototype=refs[0],sourcePrototypes=refs if (d==0 or hunter_shuttle) and pose=='Closed' else [],
                    referenceRsi=rsi,referenceState=state,referenceDirection=d,sourceDirections=directions if pose=='Closed' else open_dirs,
                    useEntityRotation=True,directionalModels=names[pose] if directions>1 and not (hunter_shuttle or cockpit) else [],
                    doorState=pose,alternateDoorModel=names[other][d],airlockLayers=deepcopy(ordered),
                    parts=deepcopy(states[state]['frames'][0]['parts']),
                    description='Door, access lights, maintenance and electrical layers use their source artwork and clocks. Leaf thickness and height are inferred.'))
                if hunter_shuttle:
                    models[-1]['fixedAirlockFacing']=True
                if cockpit:
                    models[-1]['perLayerAirlockFacing']=True
                if docking:
                    models[-1]['dockingAirlockClamp']=True
    batch.write(models)
    print(len(models),'door poses;',len(references),'exact sources')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--family',choices=('station','hunter-shuttle','alamo-cockpit','docking'),default='station')
    main(parser.parse_args().family)
