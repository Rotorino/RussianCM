"""Read a saved station tube's two mapped sprite layers before live power updates."""
PREFIX = 'CMU3DMapStationTube'
MODELS = {PREFIX+d for d in ('South','North','East','West')}
BASE = ['enum.PoweredLightLayers.Base']
GLOW = ['enum.PoweredLightLayers.Glow']
SMALL_LIGHT_BACKINGS = {'CMWallRock','CMWallReinforced','CMWallWood','WallPlastitaniumIndestructible'}


def fit_small_wall_lights(instances, library, variants, grid_context):
    import math
    from collections import defaultdict
    from ship_camera_states import mount_contact
    from sprite_states import vector2
    mounts = defaultdict(list)
    for light in instances:
        if not (light.get('modelId') or '').startswith('CMU3DMapSmallWallLight'):
            continue
        context = grid_context(light['id'])
        if not context or light.get('layoutOffset'):
            continue
        grid,x,y,grid_yaw = context
        angle = light['yaw']-grid_yaw
        if abs(math.sin(2*angle)) < 1e-5:
            mounts[grid,x-round(math.sin(angle)),y+round(math.cos(angle))].append(light)
    if not mounts:
        return
    nearest = {}
    for wall in instances:
        if wall['prototype'] not in SMALL_LIGHT_BACKINGS or wall.get('matchKind') != 'exact':
            continue
        context = grid_context(wall['id'])
        if not context or context[:3] not in mounts:
            continue
        backing = library[wall['modelId']]
        parts = variants.get(wall.get('geometryKey'),backing['parts'])
        ground = vector2(backing.get('groundOffset',(0,0)))
        for light in mounts[context[:3]]:
            facing = light['yaw']+math.pi
            delta = [wall['position'][i]+ground[i]-light['position'][i] for i in (0,1)]
            travel = mount_contact(library[light['modelId']]['parts'],light['renderYaw'],parts,
                                   wall['renderYaw'],delta,facing)
            if travel is not None and travel < nearest.get(light['id'],math.inf):
                nearest[light['id']] = travel
                light.update(layoutOffset=[travel*math.sin(facing),-travel*math.cos(facing),0],
                             layoutAlignment='small bulb socket against wall',lightBacking=wall['id'])


def resolve(instance, model, defaults, record, normalize_tint):
    from sprite_states import resolve_scene_pose
    saved = record['components']
    sprite = {**defaults.get('Sprite',{}),**saved.get('Sprite',{})}
    layers = sprite.get('layers',[])
    post = model['id'] == 'CMU3DMapSmallPostLight'
    if (instance.get('matchKind') == 'exact' and not set(record.get('missingComponents',())) - {'Destructible'} and
            (not post or sprite.get('noRot') is True and sprite.get('snapCardinals') is True) and
            not saved.get('Appearance',{}).get('data') and
            not {'PoweredLight','PoweredLightVisuals','ContainerContainer'}.intersection(saved) and
            isinstance(layers,list) and len(layers)==2 and all(isinstance(l,dict) for l in layers)):
        base,light = layers
        state = base.get('state')
        lit = light.get('visible',True)
        if (base == {'map':BASE,'state':state} and state in ('empty','burned','broken','base') and
                type(lit) is bool and light.get('map') == GLOW and light.get('state') == 'glow' and
                light.get('shader') == 'unshaded' and not set(light)-{'map','state','shader','visible'} and
                (not lit or state == 'base') and not sprite.get('enableOverrideDir')):
            sprite = {**sprite,'layers':[{'state':'glow' if lit else state}]}
            return resolve_scene_pose(instance,model,defaults,{**saved,'Sprite':sprite},normalize_tint)
    instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                    unsupportedState='Light fixture requires its saved base and glow layers or the live power owner')
    return False
