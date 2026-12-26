"""CMU14 - model the two visible layers of the original field rations."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 61084

# Pixels relative to each printed face. Depth is in grid units.
PROFILES = {
    'RMCMREWeYa': (15.5, 29, 9, 22, 7, 10),
    'RMCMREWeYaPMC': (16.5, 26, 8, 25, 7, 10),
    'CMUMREFSR': (17, 28, 9, 25, 12, 15),
    'AU14MREUPP': (16.5, 26, 8, 25, 7, 10),
}


def profile(spec, x, y, opened):
    pivot, bottom, left, right, lip, front = spec
    if opened:
        if x < left or x >= right:
            return 'Folded tab', -.012, .035
        if y < lip:
            return 'Raised flap', .027, .041
        if y < front:
            if x < left+2 or x >= right-2:
                return 'Side fold', -.036, .041
            return 'Inside', .016, .037
        if y == front:
            return 'Front rim', -.043, .041
    elif y < front:
        if y < lip:
            return 'Crimp', -.017, .017
        return 'Fold', -.033, .033
    if y >= bottom-2:
        return 'Foot', -.041, .041
    if x == left or x == right-1:
        return 'Gusset', -.032, .032
    return 'Packet', -.039, .039


def geometry(owner, state, image, make_surface):
    spec = PROFILES[owner]
    pivot, bottom = spec[:2]
    pixels = {(x, y): profile(spec, x, y, state == 'open')
              for x in range(32) for y in range(32) if image.getpixel((x, y))[3]}
    rows = list(partition(pixels))
    cols = [(y, x, b, r, style) for x, y, r, b, style in
            partition({(y, x): style for (x, y), style in pixels.items()})]
    def vec(*vs):
        return ','.join(format(v, '.8g') for v in vs)
    parts = []
    for x, y, r, b, (label, lo, hi) in min((rows, cols), key=len):
        crop = image.crop((x, y, r, b))
        lower = vec((x-pivot)*.008, lo*.7, (bottom-b)*.008)
        upper = vec((r-pivot)*.008, hi*.7, (bottom-y)*.008)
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
    art = resources / 'Textures/CMU14/ThreeD/FieldRations'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DRationArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, record in json.loads((HERE / 'field_rations.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder / file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner, file))
        meta = json.loads((folder / 'meta.json').read_bytes())
        poses = {}
        with Image.open(folder / 'closed.png') as original:
            shell = original.convert('RGBA')
        for state in ('closed', 'open'):
            info, = [v for v in meta['states'] if v['name'] == state]
            if info.get('directions', 1) != 1 or info.get('delays', [[1]]) != [[1]]:
                raise ValueError((owner, info))
            with Image.open(folder / (state+'.png')) as overlay:
                frame = Image.alpha_composite(shell, overlay.convert('RGBA'))
            if frame.size != (32, 32):
                raise ValueError((owner, frame.size))
            poses[state] = dict(frames=[dict(parts=geometry(owner, state, frame, surface))], delays=[1])
        models.append(dict(type='cmu3DModel', id='CMU3DMapRation'+owner, status='draft',
                           label=record['label'], referencePrototype=owner, sourcePrototypes=[owner],
                           referenceRsi=record['rsi'], referenceState='closed', sourceDirections=1,
                           sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                           placement='surface', parts=copy.deepcopy(poses['closed']['frames'][0]['parts']),
                           spriteStates=poses, description='Original field ration layers. See SOURCES_FIELD_RATIONS.md.'))
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_field_rations', models), ('cmu_field_rations_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
