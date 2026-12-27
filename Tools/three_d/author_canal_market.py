"""CMU14 - Banerjee's Canal factory equipment and supermarket fixtures."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 60551
FACES = ('South', 'North', 'East', 'West')


def arm(x, y, pivot):
    distance = abs(x + .5 - pivot)
    if distance < 7 and y >= 53:
        return 'Pedestal', -.207, .207
    if distance < 6 and 39 <= y <= 50:
        return 'Shoulder hub', -.186, .186
    if y >= 47 and distance > 14:
        return 'Gripper', -.079, .079
    if y <= 39 and 7 < distance < 16:
        return 'Elbow knuckle', -.145, .145
    if distance > 19:
        return 'Tool head', -.082, .082
    return 'Linkage', -.105, .105


def rack(x, y, stocked):
    if not stocked and y < 4:
        return 'Rear post cap', .445, .475
    if not stocked and y in (4, 5):
        return 'Stock shelf', -.294, .488
    if x < 4 or x >= 28:
        return 'Upright', -.289, .475
    if y in (9, 10, 17, 18, 25, 26):
        return 'Shelf lip', -.295, .479
    if stocked:
        return 'Merchandise', -.223, .462
    return 'Recessed panel', .369, .475


def geometry(state, image, make_surface, direction):
    pivot = 12.5 if state.endswith('arm2') else (24.5, 24.5, 34.5, 40.5)[direction]
    pixels = {}
    for y in range(image.height):
        for x in range(image.width):
            if not image.getpixel((x, y))[3]:
                continue
            if state.startswith('factory'):
                spec = arm(x, y, pivot)
            elif state.startswith('longrack'):
                spec = rack(x, y, state != 'longrackempty')
            elif state == 'freezerleft':
                spec = ('End cap', 0, 1.07 if y >= 26 else 1.12)
            elif state == 'freezerright':
                u = x if direction < 2 else 31-x
                if u >= 24:
                    spec = ('Vent grille', 0, 1.12)
                elif u in (6, 7, 22, 23) or y in (0, 1, 15, 16, 30, 31):
                    spec = ('Lid frame', 0, 1.07)
                else:
                    spec = ('Glass lid', 0, 1.036)
            elif state == 'soda_rack':
                if x < 6 or x >= 26:
                    spec = ('Side rail', -.33, .34)
                elif y >= 26 or y in (9, 10, 17, 18):
                    spec = ('Tray', -.364, .34)
                else:
                    spec = ('Bottles', -.267, .295)
            elif state == 'supermarketbasket5':
                if y >= 17:
                    spec = ('Basket runner' if x in (11, 12, 21, 22) else 'Basket base', -.22, .22)
                elif x < 10 or x >= 24:
                    spec = ('Wicker rim', -.245, .245)
                else:
                    spec = ('Apples', -.201, .201)
            else:
                raise ValueError(state)
            pixels[x, y] = spec
    rows = list(partition(pixels))
    cols = [(y, x, b, r, style) for x, y, r, b, style in
            partition({(y, x): style for (x, y), style in pixels.items()})]
    def vec(*vs):
        return ','.join(format(v, '.8g') for v in vs)
    parts = []
    for x, y, r, b, (label, lo, hi) in min((rows, cols), key=len):
        crop = image.crop((x, y, r, b))
        if state.startswith('factory'):
            # Place both pedestals at the transform, irrespective of the arm extension.
            lower = vec((x-pivot)*.027, lo, .0013+(64-b)*.041)
            upper = vec((r-pivot)*.027, hi, .0013+(64-y)*.041)
            axis = 'XZ'
        elif state == 'freezerleft':
            lower = vec((x-16)/32, -.374+(32-b)*.009, lo)
            upper = vec((r-16)/32, -.374+(32-y)*.009, hi)
            axis = 'XY'
        elif state == 'freezerright':
            lower = vec((x-16)/32, (16-b)/32, lo)
            upper = vec((r-16)/32, (16-y)/32, hi)
            axis = 'XY'
        elif state.startswith('supermarketbasket'):
            lower = vec((x-17)/32, lo, (0 if label == 'Basket runner' else .0035)+(21-b)*.026)
            upper = vec((r-17)/32, hi, .0035+(21-y)*.026)
            axis = 'XZ'
        else:
            bottom = 30 if state == 'soda_rack' else 28
            pitch = .0575 if state == 'soda_rack' else .042
            left, right = (x-16)*.03, (r-16)*.03
            if label == 'Rear post cap':
                # Narrow rear pins keep the stock surface clear of merchandise.
                shift = -.48 if x < 16 else .48 - 32*.008
                left, right = shift + x*.008, shift + r*.008
            lower = vec(left, lo, (bottom-b)*pitch)
            upper = vec(right, hi, (bottom-y)*pitch)
            axis = 'XZ'
        part = dict(label=label, min=lower, max=upper)
        colors = crop.getcolors(1)
        if colors and colors[0][1][3] == 255:
            part.update(color='#%02X%02X%02X' % colors[0][1][:3])
        else:
            part.update(color='#FFFFFF', surface=make_surface(crop), surfaceAxis=axis)
        parts.append(part)
    if not 1 <= len(parts) <= 128:
        raise ValueError((state, len(parts)))
    return parts


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/CanalMarket'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DMarketArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE / 'canal_market.json').read_bytes()).items():
        folder = project / record['folder']
        state = record['state']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder / file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner, file))
        meta = json.loads((folder / 'meta.json').read_bytes())
        info, = [v for v in meta['states'] if v['name'] == state]
        width, height = meta['size']['x'], meta['size']['y']
        directions = info.get('directions', 1)
        delays = info.get('delays', [[1]]*directions)
        with Image.open(folder / (state+'.png')) as image:
            sheet = image.convert('RGBA')
        base_id = 'CMU3DCanal'+owner
        names = [base_id+suffix for suffix in FACES] if directions == 4 else [base_id]
        index = 0
        for direction, name in enumerate(names):
            frames = []
            for _ in delays[direction]:
                top, left = divmod(index, sheet.width // width)
                x, y = left*width, top*height
                frame = sheet.crop((x, y, x+width, y+height))
                frames.append(dict(parts=geometry(state, frame, surface, direction)))
                index += 1
            model = dict(type='cmu3DModel', id=name, status='draft', label=record['label'],
                         referencePrototype=owner, sourcePrototypes=[owner] if direction == 0 else [],
                         referenceRsi=record['rsi'], referenceState=state, sourceDirections=directions,
                         sourceSpriteOffset=record['offset'], sourceSpriteRotates=True, useEntityRotation=True,
                         parts=copy.deepcopy(frames[0]['parts']),
                         spriteStates={state:dict(frames=frames, delays=delays[direction])},
                         description='Original Canal artwork. Inferred dimensions and clearances in SOURCES_CANAL_MARKET.md.')
            if directions == 4:
                model.update(referenceDirection=direction, directionalModels=names,
                             yawOffset=(0, -180, -90, 90)[direction])
            if state == 'supermarketbasket5':
                model['placement'] = 'surface'
            if state == 'longrackempty':
                # A rigid, single-state shelf exposes its top to the placement system.
                model['supportSurface'] = 'Stock shelf'
                del model['spriteStates'], model['sourceSpriteOffset'], model['sourceSpriteRotates']
            models.append(model)
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_canal_market', models), ('cmu_canal_market_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
