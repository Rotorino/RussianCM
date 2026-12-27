"""CMU14 - model the Charon wall fixtures from the original directional frames."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 61629
FACINGS = ('South', 'North', 'East', 'West')


def profile(kind, x, y, direction, state):
    if kind == 'Phone':
        if direction == 1:
            return ('Top ridge', .565) if y == 28 else ('Housing', .548)
        if direction in (2, 3):
            across = x-5 if direction == 2 else 26-x
            if across < 3:
                return 'Receiver', .61
            return ('Dial', .58) if across < 7 else ('Casing', .555)
        if 14 <= y < 17 and 9 <= x < 22:
            return 'Indicator', .589
        if 10 <= x < 18 and 17 <= y <= 24:
            return 'Keypad', .601
        if x >= 18 and y >= 17:
            return ('Cradle', .576) if state.endswith('_ear') else ('Receiver', .63)
        return ('Cord', .565) if y >= 25 else ('Housing', .58)
    if kind == 'News':
        if x in (7, 24) or y in (6, 28):
            return 'Case', .56
        if 9 <= x <= 22 and 9 <= y <= 19:
            return 'Screen', .58
        if y >= 22:
            return ('Controls', .638) if y <= 24 else ('Chin', .603)
        return 'Bezel', .605
    if kind == 'Board':
        return ('Frame', .523) if x in (4, 26) or y in (11, 24) else ('Cork', .523)
    if kind.startswith('Notices'):
        return ('Pins', .53) if y == 15 else ('Sheet', .526)
    if kind == 'Darts':
        r = (x-15.5)**2 + (y-15.5)**2
        return ('Rim', .541) if r > 72 else ('Bull', .536) if r < 4 else ('Target', .531)
    if kind == 'Switch':
        return ('Rocker', .541) if 14 <= x <= 16 and 15 <= y <= 17 else ('Plate', .508)
    if kind == 'Calendar':
        return ('Binding', .513) if y <= 8 else ('Pages', .5)
    return ('Print', .488) if kind == 'Poster' else ('Stencil', .486)


def geometry(kind, state, image, direction, make_surface):
    back = .523 if kind.startswith('Notices') else .478
    pitch = .029 if kind in ('Board','Notices3','Notices4') else 1/32
    pivot, height = 16, 1.91
    if kind == 'Phone':
        pivot = (15.5,16.5,10.5,21.5)[direction]
        height = (2.04,2.26,1.93,1.84)[direction]
    # East mount at the excavation checkpoint sits 17 source pixels into the next tile.
    inset = 17/32 if kind == "Phone" and direction == 2 else 0
    pixels = {(x, y): profile(kind, x, y, direction, state)
              for x in range(32) for y in range(32) if image.getpixel((x, y))[3]}
    rows = list(partition(pixels))
    cols = [(y, x, b, r, style) for x, y, r, b, style in
            partition({(y, x): style for (x, y), style in pixels.items()})]
    def vec(*vs):
        return ','.join(format(v, '.8g') for v in vs)
    parts = []
    for x, y, r, b, (label, depth) in min((rows, cols), key=len):
        crop = image.crop((x, y, r, b))
        lower = vec((x-pivot)*pitch, inset-depth, height+(16-b)/32)
        upper = vec((r-pivot)*pitch, inset-back, height+(16-y)/32)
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
    art = resources / 'Textures/CMU14/ThreeD/CharonFixtures'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DCharonArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE / 'charon_fixtures.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder / file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner, file))
        meta = json.loads((folder / 'meta.json').read_bytes())
        kind = record['kind']
        phone = kind == 'Phone'
        count = 4 if phone else 1
        names = ['CMU3DCharonFixture' + kind + (face if phone else '') for face in FACINGS[:count]]
        for d, name in enumerate(names):
            poses = {}
            for state in record['states']:
                info, = [v for v in meta['states'] if v['name'] == state]
                delays = info.get('delays', [[1]]*count)
                if info.get('directions', 1) != count or len(delays) != count:
                    raise ValueError((owner, info))
                with Image.open(folder / (state+'.png')) as src:
                    sheet = src.convert('RGBA')
                frames = []
                for i in range(len(delays[d])):
                    row, col = divmod(sum(map(len, delays[:d])) + i, sheet.width//32)
                    frame = sheet.crop((col*32, row*32, col*32+32, row*32+32))
                    if record['color']:
                        from PIL import ImageChops
                        frame = ImageChops.multiply(frame, Image.new('RGBA', (32,32), record['color']))
                    frames.append(dict(parts=geometry(kind, state, frame, d, surface)))
                poses[state] = dict(frames=frames, delays=delays[d])
            first = record['states'][0]
            model = dict(type='cmu3DModel', id=name, status='draft', label=record['label'],
                         referencePrototype=owner, sourcePrototypes=[] if d else [owner],
                         referenceRsi=record['rsi'], referenceState=first, sourceDirections=count,
                         wallMounted=True, useEntityRotation=phone,
                         parts=copy.deepcopy(poses[first]['frames'][0]['parts']),
                         description='Wall fixture from Charon. See SOURCES_CHARON_FIXTURES.md.')
            if phone:
                model.update(directionalModels=names.copy(), referenceDirection=d)
            if phone or kind == 'News':
                model.update(spriteStates=poses, sourceSpriteOffset='0,0', sourceSpriteRotates=phone)
            if record['color']:
                model.update(bakedSpriteTint=record['color'])
            models.append(model)
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_charon_fixtures', models), ('cmu_charon_fixtures_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
