"""CMU14 - model the parked vehicles at Canal and Hybrisa from the original directional frames."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 61715


# Depth factors and parking shifts in source pixels. Fit the stacked rows on
# Canal and retain room for Hybrisa's road dividers and loading equipment.
PARKING = {
    'mizutani_orange_damage_f': (.78, 2.5),
    'small_truck_medical_f': (.88, 8),
    'armored_truck_blue_f': (.92, 8),
    'box_van_mining': (.84, 5),
    'armored_truck_wy_black_loaded_f': (.85, 4),
    'longtruck_wy_blue': (1, 4),
}


def panel(state, x, y, width):
    if state.endswith('_f'):
        x = width - 1 - x
    if state.startswith('mizutani_'):
        if y < 29:
            return 'Roof', .32
        if y < 37 and x >= 53:
            return 'Rear window', .31
        if y < 36 and x < 22:
            return 'Windshield', .333
        if y < 42 and 13 <= x < 51:
            return 'Crushed cabin' if 'damage' in state else 'Cabin', .317 if 'damage' in state else .379
        if y >= 51:
            return 'Sill', .305
        if y >= 44 and (x < 7 or x >= 57):
            return 'Impact bar', .446
        if x < 10:
            return 'Hood', .39
        return 'Body', .413
    if state.startswith('box_van'):
        if y < 24:
            return 'Roof cap', .36
        if x < 17 and y < 38:
            return 'Cab glazing', .335
        if y < 34:
            return 'Cargo shell', .419
        if y < 48:
            return ('Load door', .401) if x >= 22 else ('Cab', .441)
        return 'Fenders', .454
    if state.startswith('armored'):
        if x < 32:
            if y < 42:
                return ('Windshield', .359) if x < 18 else ('Cab roof', .407)
            return 'Armored cab', .465
        if y < 22:
            return 'Load', .33
        if y < 44:
            return 'Cargo enclosure', .414
        return 'Frame', .453
    if x < 19:
        if y < 26:
            return 'Cab roof', .398
        if y < 38:
            return ('Windshield', .359) if x < 6 else ('Cab windows', .385)
        return 'Cab', .431
    if state.startswith('longtruck'):
        if y < 39:
            return ('Container post', .47) if x < 28 or x >= 118 else ('Container wall', .425)
        if y < 48:
            return 'Trailer', .469
        return 'Underframe', .352
    if y < 40:
        if 'cargo' in state or 'medical' in state:
            return ('Barrel rim', .373) if y < 24 else ('Payload', .345)
        return 'Bed panel', .36
    return ('Side rail', .434) if y < 48 else ('Subframe', .351)


def geometry(state, image, surface):
    w, h = image.size
    _, _, width, ground = image.getbbox()
    # Read axle centers from distinct tread contacts on each sheet, including wrecks.
    runs = []
    for x in range(width):
        if image.getpixel((x,ground-1))[3]:
            if not runs or runs[-1][1] != x:
                runs.append([x,x])
            runs[-1][1] = x+1
    if len(runs) != (5 if state.startswith('longtruck') else 3 if state.startswith('small_truck') else 2):
        raise ValueError((state,runs))
    radius = 5 if state.startswith('mizutani') else 6 if state.startswith('box_van') else 7
    centers = [(a+b)/2 for a,b in runs]
    # The tire width is inferred independently of the painted side. Keep shards
    # under the wrecks between the wheel pairs and clear of the road divider.
    inner = .325 if state in ('mizutani_pink_damage_f', 'mizutani_turquoise_damage',
                                'mizutani_orange_damage_f') else .255
    outer = .414 if state == 'mizutani_orange_damage_f' else .458
    pixels = {}
    for x in range(width):
        for y in range(ground):
            if not image.getpixel((x,y))[3]:
                continue
            if y >= ground-2*radius and any(abs(x+.5-c) <= radius+1 for c in centers):
                pixels[x,y] = 'Tread', outer
            else:
                pixels[x,y] = panel(state,x,y,width)
    def vec(*v):
        return ','.join(format(i,'.8g') for i in v)
    def block(x, y, r, b, lo, hi, label, **kw):
        scale = PARKING.get(state, (1,0))[0]
        lo,hi = lo*scale,hi*scale
        parts.append(dict(label=label, min=vec((x-w/2)/32, lo, (ground-b)/32),
                          max=vec((r-w/2)/32, hi, (ground-y)/32), **kw))
    parts = []
    rows = list(partition(pixels))
    cols = [(y,x,b,r,style) for x,y,r,b,style in
            partition({(y,x): style for (x,y),style in pixels.items()})]
    for x,y,r,b,(label,depth) in min((rows,cols),key=len):
        crop = image.crop((x,y,r,b))
        colors = crop.getcolors(1)
        if colors and colors[0][1][3]==255:
            art = dict(color='#%02X%02X%02X' % colors[0][1][:3])
        else:
            art = dict(color='#FFFFFF',surface=surface(crop),surfaceAxis='XZ')
        if label == 'Tread':
            block(x,y,r,b,-depth,-inner,'Near tire',**art)
            block(x,y,r,b,inner,depth,'Far tire',**art)
        else:
            block(x,y,r,b,-depth,depth,label,**art)
    for c in centers:
        block(c-1,ground-radius-1,c+1,ground-radius+1,-inner,inner,'Axle',shape='CylinderY',color='#3C4246')
        block(c-1,ground-2*radius,c+1,ground-radius-1,-.12,.12,'Spring',color='#252B30')
    if len(parts)>128:
        raise ValueError((state,len(parts)))
    return parts


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/StreetVehicles'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DStreetPaint'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE / 'street_vehicles.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder/file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner,file))
        state = record['state']
        meta = json.loads((folder/'meta.json').read_bytes())
        info, = [v for v in meta['states'] if v['name']==state]
        if info.get('directions',1)!=1:
            raise ValueError(owner)
        delays, = info.get('delays',[[1]])
        w,h = meta['size']['x'],meta['size']['y']
        offset = w//2-16
        poses = []
        with Image.open(folder/(state+'.png')) as original:
            sheet = original.convert('RGBA')
        for i in range(len(delays)):
            row,col = divmod(i,sheet.width//w)
            image = sheet.crop((col*w,row*h,col*w+w,row*h+h))
            poses.append(dict(parts=geometry(state,image,surface)))
        models.append(dict(type='cmu3DModel',id='CMU3DMapVehicle'+owner.removeprefix('RMCPropVehicle'),
                           label=record['label'],status='draft',referencePrototype=owner,
                           sourcePrototypes=[owner],referenceRsi=record['rsi'],referenceState=state,
                           sourceDirections=1,sourceSpriteOffset=record['offset'],useEntityRotation=True,
                           sourceSpriteRotates=True,groundOffset=f'{offset/32},{PARKING.get(state,(1,0))[1]/32}',rotateGroundOffset=True,
                           parts=copy.deepcopy(poses[0]['parts']),
                           spriteStates={state:dict(frames=poses,delays=delays)},
                           description='See SOURCES_STREET_VEHICLES.md for original paint, wheel contacts and pivots.'))
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_street_vehicles', models), ('cmu_street_vehicles_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
