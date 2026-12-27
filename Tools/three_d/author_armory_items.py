"""CMU14 - model the stock armory items and packet layers."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 62489
VIEWS = ('South', 'North', 'East', 'West')


def geometry(packet, state, frame, surface):
    left, top, right, bottom = frame.getbbox()
    px, py = 16, 16
    pitch = .009 if packet else .008
    pixels = {}
    for x in range(left, right):
        for y in range(top, bottom):
            if not frame.getpixel((x,y))[3]:
                continue
            if packet:
                if x < left+2 or x >= right-2:
                    shape = 'Side fold', .036
                elif y < top+3:
                    shape = ('Open flap', .021) if state.endswith('_e') else ('Sealed top', .045)
                elif y >= bottom-2:
                    shape = 'Seam', .029
                else:
                    shape = ('Lining', .018) if state.endswith('_e') else ('Packet', .051)
            elif y < top+3:
                shape = 'Cap', .023
            elif y >= bottom-2:
                shape = 'Heel', .021
            elif x in (left,right-1):
                shape = 'Edge', .018
            elif x in (left+1,right-2):
                shape = 'Shoulder', .028
            else:
                shape = 'Body', .029
            pixels[x,y] = shape
    rows = list(partition(pixels))
    cols = [(y,x,b,r,style) for x,y,r,b,style in
            partition({(y,x): style for (x,y),style in pixels.items()})]
    def vec(*v):
        return ','.join(format(z,'.8g') for z in v)
    parts = []
    for x,y,r,b,(label,height) in min((rows,cols),key=len):
        crop = frame.crop((x,y,r,b))
        part = dict(label=label, min=vec((x-px)*pitch,(py-b)*pitch,0),
                    max=vec((r-px)*pitch,(py-y)*pitch,height))
        one = crop.getcolors(1)
        if one and one[0][1][3] == 255:
            part.update(color='#%02X%02X%02X' % one[0][1][:3])
        else:
            part.update(color='#FFFFFF',surface=surface(crop),surfaceAxis='XY')
        parts.append(part)
    if not 1 <= len(parts) <= 128:
        raise ValueError((state,len(parts)))
    return parts


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/ArmoryItems'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DArmoryArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE/'armory_items.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder/file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner,file))
        meta = json.loads((folder/'meta.json').read_bytes())
        packet = record['packet']
        prefix = 'CMU3DArmoryPacket' if packet else 'CMU3DTimer'
        directional = owner == 'RMCGrenadeIncendiary'
        ids = [prefix + owner + v for v in VIEWS] if directional else [prefix+owner]
        if meta['size'] != dict(x=32,y=32):
            raise ValueError(owner)
        for d, uid in enumerate(ids):
            poses = {}
            for state in record['states']:
                info, = [v for v in meta['states'] if v['name']==state]
                count = 4 if directional and state=='primed' else 1
                if info.get('directions',1) != count:
                    raise ValueError((owner,state))
                delays = info.get('delays',[[1]]*count)
                index = d if count>1 else 0
                frames = []
                with Image.open(folder / (state+'.png')) as image:
                    sheet = image.convert('RGBA')
                for i in range(len(delays[index])):
                    row,col = divmod(sum(map(len,delays[:index]))+i,sheet.width//32)
                    frame = sheet.crop((col*32,row*32,col*32+32,row*32+32))
                    # Source already contains the turned view. Undo it locally,
                    # because the renderer still applies the entity yaw.
                    if index:
                        frame = frame.transpose((None, Image.Transpose.ROTATE_180,
                                                Image.Transpose.ROTATE_270, Image.Transpose.ROTATE_90)[index])
                    frames.append(dict(parts=geometry(packet,state,frame,surface)))
                poses[state] = dict(frames=frames,delays=delays[index])
            initial = record['states'][0]
            model = dict(type='cmu3DModel',id=uid,status='draft',label=record['label'],
                         referencePrototype=owner,sourcePrototypes=[] if d else [owner],
                         referenceRsi=record['rsi'],referenceState=initial,sourceDirections=len(ids),
                         sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                         placement='surface',parts=copy.deepcopy(poses[initial]['frames'][0]['parts']),
                         spriteStates=poses,description='See SOURCES_ARMORY_ITEMS.md for artwork and frame order.')
            if directional:
                model.update(directionalModels=ids.copy(),referenceDirection=d)
            models.append(model)
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_armory_items', models), ('cmu_armory_items_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
