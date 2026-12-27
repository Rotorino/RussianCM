"""Resolve the ship camera's two differently directed RSI states."""
SWEEP = 'CMU3DMapShipCameraSweepSouth'
FIXED = 'CMU3DMapShipCameraFixedSouth'
LAYER = ['enum.SurveillanceCameraVisualsKey.Layer']
RSI = '_RMC14/Structures/Wallmounts/camera.rsi'
HULLS = {prefix+suffix for prefix in ('CMAlamoWall','CMNormandyWall') for suffix in ('50','69','98')}
MOUNT_BACKINGS = {'RMCWallContainmentEast','RMCWindowBunker','RMCWindowHangar'}


def mount_contact(plate, plate_yaw, support, support_yaw, delta, facing):
    """Signed travel toward the backing until the first solid touches the camera."""
    import math
    from build_models import part_bounds
    normal = math.sin(facing),-math.cos(facing)
    lateral = math.cos(facing),math.sin(facing)
    def boxes(parts,yaw,offset):
        c,s = math.cos(yaw),math.sin(yaw)
        for part in parts:
            if part.get('shape','Box')!='Box':
                continue
            a,b = part_bounds(part)
            pts = [(x*c-y*s+offset[0],x*s+y*c+offset[1]) for x in (a[0],b[0]) for y in (a[1],b[1])]
            across = [x*lateral[0]+y*lateral[1] for x,y in pts]
            depth = [x*normal[0]+y*normal[1] for x,y in pts]
            yield min(across),max(across),a[2],b[2],min(depth),max(depth)
    plates = list(boxes(plate,plate_yaw,(0,0)))
    distances = [wall[4]-p[5] for wall in boxes(support,support_yaw,delta) for p in plates
                 if min(wall[1],p[1])-max(wall[0],p[0])>1e-5 and min(wall[3],p[3])-max(wall[2],p[2])>1e-5]
    return min(distances,default=None)


def fit_colony_mounts(instances,library,variants,grid_context,support_cells):
    import math
    from sprite_states import vector2
    supports={e['id']:e for e in instances if e.get('prototype') in MOUNT_BACKINGS and e.get('matchKind')=='exact'}
    for e in instances:
        if e.get('layoutAlignment')!='camera at source mounting foot' or not (ctx:=grid_context(e['id'])):
            continue
        grid,x,y,gyaw=ctx
        facing=e['yaw']
        if abs(math.sin(2*(facing-gyaw)))>1e-5:
            continue
        targets=support_cells.get((grid,x+round(math.sin(facing-gyaw)),y-round(math.cos(facing-gyaw))),())
        if not targets:
            continue
        model=library[e['modelId']]
        plate=reverse_camera_depth(model['parts'],model['referenceDirection'])
        ox,oy,_=e['layoutOffset']
        contacts=[]
        for uid in targets:
            if uid not in supports:
                continue
            target=supports[uid]
            backing=library[target['modelId']]
            shift=target.get('layoutOffset',(0,0,0))
            ground=vector2(backing.get('groundOffset',(0,0)))
            delta=[target['position'][i]+shift[i]+ground[i]-e['position'][i]-v for i,v in enumerate((ox,oy))]
            dist=mount_contact(plate,e['renderYaw'],variants.get(target.get('geometryKey'),backing['parts']),
                               target['renderYaw'],delta,facing)
            if dist is not None:
                contacts.append((dist,target['id']))
        if contacts:
            d,uid=min(contacts)
            e.update(layoutOffset=[ox+d*math.sin(facing),oy-d*math.cos(facing),0],
                     layoutAlignment='camera against modeled backing ahead',cameraBacking=uid)


def reverse_camera_depth(parts, direction):
    from build_models import vector
    result=[]
    axis=1 if direction<2 else 0
    for part in parts:
        low,high=list(vector(part['min'])),list(vector(part['max']))
        low[axis],high[axis]=-high[axis],-low[axis]
        result.append({**part,'min':low,'max':high})
    return result


def colony_source(instance, defaults, record):
    saved = record['components']
    sprite = {**defaults.get('Sprite',{}),**saved.get('Sprite',{})}
    layers = sprite.get('layers',[])
    return (instance['matchKind'] == 'exact' and not set(record.get('missingComponents',())) - {'Destructible'} and
            'SurveillanceCameraVisuals' not in saved and not saved.get('Appearance',{}).get('data') and
            defaults.get('SurveillanceCameraVisuals',{}).get('sprites') ==
            {'Active':'camera','Disabled':'camera_off','InUse':'camera_in_use'} and
            not sprite.get('enableOverrideDir') and isinstance(layers,list) and len(layers)==1 and
            isinstance(layers[0],dict) and layers[0].get('map')==LAYER)


def select(instance, defaults, record, library):
    saved = record['components']
    sprite = {**defaults.get('Sprite',{}),**saved.get('Sprite',{})}
    owner = defaults.get('SurveillanceCameraVisuals',{}).get('sprites',{})
    layers = sprite.get('layers',[])
    if (instance['matchKind'] != 'exact' or record.get('missingComponents') or
            saved.get('Appearance',{}).get('data') or 'SurveillanceCameraVisuals' in saved or
            sprite.get('sprite') != RSI or owner != {'Active':'camera','Disabled':'camera','InUse':'camera1'} or
            not isinstance(layers,list) or len(layers) != 1 or not isinstance(layers[0],dict) or layers[0].get('map') != LAYER):
        return None
    sweep = instance.get('modelId',SWEEP)
    target = {'camera':sweep,'camera1':sweep.replace('CameraSweep','CameraFixed')}.get(layers[0].get('state'))
    return target if target in library else None
