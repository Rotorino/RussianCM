"""Match the saved housing, display and two independent radio activity lamps."""
import math

from sprite_states import resolve_scene_pose, vector2

MODEL = 'CMU3DWallIntercom'
LAYER_KEYS = ('enum.PowerDeviceVisualLayers.Powered','enum.RadioDeviceVisualLayers.Broadcasting',
              'enum.RadioDeviceVisualLayers.Speaker')
STATES = ('intercom','broadcasting','speaker')


def offset_mount(position, local_offset, yaw, context, transforms, cells):
    def rotate(x,y,a):
        c,s=math.cos(a),math.sin(a)
        return c*x-s*y,s*x+c*y
    dx,dy=rotate(*local_offset,yaw)
    if context:
        grid,_,_,grid_yaw=context
        gx,gy,_,_=transforms.resolve(grid)
        x,y=rotate(position[0]-gx,position[1]-gy,-grid_yaw)
        ox,oy=rotate(dx,dy,-grid_yaw)
        tx,ty=math.floor(x+ox),math.floor(y+oy)
        if 'walls' in cells[grid,tx,ty]:
            # Project the saved sprite centre onto the wall face toward its
            # original entity; keep its position along that face.
            cx,cy=tx+.5,ty+.5
            vx,vy=x-cx,y-cy
            if abs(vx)+abs(vy)>1e-5:
                normal=(math.copysign(1,vx),0) if abs(vx)>abs(vy) else (0,math.copysign(1,vy))
                yaw=grid_yaw+math.atan2(normal[0],-normal[1])
            nx,ny=math.sin(yaw-grid_yaw),-math.cos(yaw-grid_yaw)
            correction=(cx-x-ox)*nx+(cy-y-oy)*ny
            shift=rotate(ox+correction*nx,oy+correction*ny,grid_yaw)
            return yaw,[*shift,0],'intercom on offset wall face'
    return yaw,[dx-.478*math.sin(yaw),dy+.478*math.cos(yaw),0],'intercom at saved sprite offset'


def resolve(instance,model,defaults,record,normalize_tint):
    saved = record['components']
    sprite = {**defaults.get('Sprite',{}),**saved.get('Sprite',{})}
    layers = sprite.get('layers',[])
    try:
        offset = vector2(sprite.get('offset',(0,0)))
    except (ValueError,TypeError):
        offset = None
    valid = (instance.get('matchKind')=='exact' and not record.get('missingComponents') and
             not saved.get('Appearance',{}).get('data') and 'GenericVisualizer' not in saved and
             not sprite.get('enableOverrideDir') and offset is not None and
             isinstance(layers,list) and len(layers)==4 and layers[0]=={'state':'intercom-p'})
    if valid:
        for layer,state,key in zip(layers[1:],STATES,LAYER_KEYS):
            if (not isinstance(layer,dict) or set(layer)-{'map','shader','state','visible'} or
                    layer.get('map')!=[key] or layer.get('state')!=state or layer.get('shader')!='unshaded' or
                    type(layer.get('visible',True)) is not bool):
                valid=False
                break
    if not valid:
        instance.update(baseModelId=model['id'],modelId=None,matchKind='unmapped',modelStatus=None,
                        unsupportedState='Wall intercom requires its source display and both radio layers')
        return False
    state = 'intercom' if layers[1].get('visible',True) else 'intercom-p'
    view = {**sprite,'offset':'0,0','layers':[{'state':state}]}
    if not resolve_scene_pose(instance,model,defaults,{**saved,'Sprite':view},normalize_tint):
        return False
    instance['intercomIndicators'] = [l['state'] for l in layers[2:] if l.get('visible',True)]
    if any(offset):
        instance['intercomLocalOffset'] = offset
    return True
