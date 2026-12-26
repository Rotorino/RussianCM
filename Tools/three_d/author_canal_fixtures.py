"""CMU14 - Banerjee's Canal shop floor and power plant fixtures."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 60469
FACES = ('South', 'North', 'East', 'West')


def slot(x, y):
    # The source sheet puts the lamp and lever beyond the solid cabinet.
    # The stepped lower face leaves the saved row of stools clear.
    if x >= 20:
        if y <= 45:
            return 'Lever knob', -.16, -.097
        if x == 22:
            return 'Lever rod', -.142, -.114
        return 'Lever pivot', -.16, -.037
    if y < 29:
        return 'Arched top', -.181, -.012
    if x < 2 or x >= 18:
        return 'Case rail', -.191, -.012
    if y < 34:
        return 'Lamp', -.217, -.012
    if 4 <= x < 16 and 36 <= y < 46:
        return 'Reels', -.154, -.012
    if y < 47:
        return 'Bezel', -.185, -.012
    if y < 54:
        return 'Console', -.195, -.012
    if y < 61 and 4 <= x < 16:
        return 'Cash door', -.172, -.012
    return 'Plinth', -.18, -.012


def transformer(x, y):
    # Two banks separated by a recessed bridge. Rails follow the thin conductors.
    u = min(x, 63-x)
    if u == 12 and (y < 19 or y >= 54) or u == 13 and y == 61:
        return 'Guard foot', 0, .55
    if y >= 62 and 17 <= u < 20:
        return 'Terminal foot', 0, .93
    if u < 16:
        return 'Guard rail', .32, .55
    if u < 26:
        if y in (11, 12, 13, 32, 33, 34, 52, 53, 54):
            return 'Band', 0, 1.31
        if y < 6 or y >= 59:
            return 'End bell', .25, .93
        return 'Winding', 0, 1.17 if 18 <= u < 24 else 1.02
    if u < 28:
        return 'Tie rod', .21, .67
    return 'Core', 0, .9


def geometry(state, image, make_surface, direction):
    pixels = {}
    for y in range(image.height):
        for x in range(image.width):
            if not image.getpixel((x, y))[3]:
                continue
            if state == 'transformer':
                spec = transformer(x, y)
            elif state.startswith('slotmachine'):
                spec = slot(x, y)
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
        if state == 'transformer':
            lower = vec((x-16)/32, (16-b)/32, lo)
            upper = vec((r-16)/32, (16-y)/32, hi)
            axis = 'XY'
        else:
            lower = vec((x-10)*.028125, lo, (64-b)*.04)
            upper = vec((r-10)*.028125, hi, (64-y)*.04)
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
    art = resources / 'Textures/CMU14/ThreeD/CanalFixtures'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DCanalFixtureArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE / 'canal_fixtures.json').read_bytes()).items():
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
                         description='Original Canal artwork. Inferred dimensions and clearances in SOURCES_CANAL_FIXTURES.md.')
            if directions == 4:
                model.update(referenceDirection=direction, directionalModels=names)
            models.append(model)
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_canal_fixtures', models), ('cmu_canal_fixtures_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
