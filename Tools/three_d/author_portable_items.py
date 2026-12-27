"""CMU14. Author source-scale solid ground poses for the inventory in portable_items.json."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from model_yaml import native_part_bounds
from PIL import Image

from surfaces import png_bytes

FIRST = 55967
HERE = Path(__file__).resolve().parent


def thickness(family, owner, x, y, box, edge, span):
    """Lower and upper faces in source pixels. The broad side rests on the support."""
    left, top, right, bottom = box
    u = (x + .5 - left) / (right - left)
    v = (y + .5 - top) / (bottom - top)
    width, height = span
    radius = ((2*u - 1)**2 + (2*v - 1)**2)**.5
    # The rim bands follow the silhouette, including holes between straps.
    def round_section(label, depth, layers=3):
        fraction = min(1, edge / layers)
        gap = round((1 - fraction) * depth * 1.5) / 4
        return label, gap, depth - gap

    if family == 'helmet':
        if v > .82:
            return 'Chin trim', .25, 2.5
        if v > .55:
            return 'Visor band', 0, 4 if edge == 1 else 6
        return 'Crown', 0, (3, 5, 7, 8)[min(edge, 4)-1]
    if family == 'cap':
        if v > .64:
            return 'Brim', 0, 1
        return 'Crown', 0, (1.5, 2.5, 4)[min(edge, 3)-1]
    if family == 'mask':
        if u < .18 or u > .82:
            return 'Side strap', 0, .75
        return 'Face piece', 0, 1.5 if edge == 1 else 3
    if family == 'vest':
        if u < .2 or u > .8:
            return 'Sleeve', 0, 1.5
        if v < .25:
            return 'Collar', 0, 2.5
        if .45 <= u <= .55:
            return 'Closure', 0, 4
        return 'Panel', 0, 2 if edge == 1 else 3.5
    if family == 'rig':
        return ('Strap', 0, 1) if edge < 2 else ('Pocket', 0, 3 if edge == 2 else 4)
    if family == 'fabric':
        return 'Cloth', 0, .5 if edge == 1 else 1
    if family == 'card':
        return 'Edge' if edge == 1 else 'Face', 0, .25 if edge == 1 else .375
    if family == 'book':
        return ('Spine', 0, 2.5) if u < .2 else ('Bound pages', 0, 2)
    if family == 'board':
        return ('Board', 0, 1) if edge <= 2 else ('Components', 0, 1.75)
    if family == 'rounds':
        if v > .8:
            return 'Brass', 0, 2.5
        return ('Crimp', .5, 1.75) if v < .2 else ('Hull', 0, 2.25)
    if family == 'bottle':
        if v < .3:
            return 'Neck', 2, 5
        if v < .42:
            return 'Shoulder', 1, 6
        return round_section('Bottle', 7, 4)
    if family == 'meal':
        return ('Lid', 2, 3) if v < .33 else round_section('Tin', 6)
    if family == 'tube':
        if v < .16:
            return 'End fitting', .5, 3.5
        return round_section('Barrel', min(6, max(2, min(right-left, bottom-top) // 2)))
    if family == 'wheel':
        return ('Hub', 0, 7) if radius < .55 else ('Tread', 0, 6 if edge == 1 else 9)
    if family == 'ball':
        return round_section('Leather', 11, 6)
    if owner == 'ToyFigurineQueen':
        return ('Limbs', 0, 2) if edge == 1 else ('Body', 0, 4)
    if family in ('fruit', 'cloth'):
        return round_section('Rounded body', min(9, max(2, min(right-left, bottom-top) - 1)), 4)
    if family == 'food':
        if 'Pizza' in owner or 'Cookie' in owner:
            return 'Crust', 0, 1.5 if edge == 1 else 1
        return round_section('Food', 4)
    if family == 'axe':
        if owner == 'RMCFireAxe':
            if x < 9:
                return ('Blade edge', 1, 2) if y > 20 else ('Head', 0, 3)
            return round_section('Haft', 2.75, 2)
        if v < .4:
            return 'Head', 0, 3
        return round_section('Grip', 2.25, 2)
    if family == 'blade':
        if 'Scabbard' in owner:
            return round_section('Sheath', 3, 2)
        if v > .68:
            return round_section('Grip', 2.5, 2)
        return 'Blade', .75, 1.5 if edge == 1 else 2
    if family == 'rod':
        if owner == 'CMUYautjaChainwhip':
            return ('Links', 0, 1.5) if v < .7 else ('Grip', 0, 2.5)
        if owner == 'Dart':
            return ('Fletching', 0, 1.5) if v < .37 else ('Point', .5, 1)
        if edge >= 3 or min(width, height) > 5:
            return 'Fitting', 0, 3
        return 'Shaft', .5 if edge == 1 else 0, 2 if edge == 1 else 2.5
    if family == 'shield':
        return 'Shield', 0, 1 if u < .23 or u > .77 else 2.5
    if family == 'strings':
        return ('Neck', .5, 2) if edge < 2 else ('Sound box', 0, 4)
    if family == 'pack':
        return ('Strap', 0, 1) if v < .24 else ('Folded bag', 0, 4 if edge == 1 else 6)
    if family == 'case':
        depth = 1.5 if 'Cassette' in owner else 4
        return ('Lid', 0, depth + .5) if v < .24 else ('Case', 0, depth)
    if family == 'hand':
        return ('Grip', .5, 2.5) if v > .6 else round_section('Housing', 5)
    if family == 'imager':
        return ('Housing', 0, 2) if edge <= 2 else ('Control panel', 0, 3)
    if family == 'attach':
        return ('Mount', 0, 1.5) if v > .65 else round_section('Body', 3)
    raise ValueError(family)


def partition(grid):
    # Merge solid pixels of equal depth. Compare both scanning directions to
    # keep the part count low without spanning holes or changing the artwork.
    rest = dict(grid)
    for x, y in sorted(grid, key=lambda p: (p[1], p[0])):
        if (x, y) not in rest:
            continue
        value = grid[x, y]
        end = x
        while rest.get((end, y)) == value:
            end += 1
        bottom = y + 1
        while all(rest.get((i, bottom)) == value for i in range(x, end)):
            bottom += 1
        for j in range(y, bottom):
            for i in range(x, end):
                del rest[i, j]
        yield x, y, end, bottom, value


def geometry(family, owner, image, surface):
    solid = {(x, y) for y in range(32) for x in range(32) if image.getpixel((x, y))[3]}
    box = image.getbbox()
    if not box or image.size != (32, 32):
        raise ValueError(owner)
    grid = {}
    for x, y in solid:
        def extent(dx, dy):
            length = 1
            while (x + length*dx, y + length*dy) in solid:
                length += 1
            return length
        l, r, t, b = extent(-1, 0), extent(1, 0), extent(0, -1), extent(0, 1)
        grid[x, y] = thickness(family, owner, x, y, box, min(l, r, t, b), (l+r-1, t+b-1))
    floor = min(lo for label, lo, hi in grid.values())
    horizontal = list(partition(grid))
    vertical = [(y, x, b, r, shape) for x, y, r, b, shape in
                partition({(y, x): shape for (x, y), shape in grid.items()})]
    runs = min((horizontal, vertical), key=len)
    parts = []
    for x, y, r, b, (label, low, high) in runs:
        piece = image.crop((x, y, r, b))
        part = dict(label=label, min=[(x-16)/32, (16-b)/32, (low-floor)/32],
                    max=[(r-16)/32, (16-y)/32, (high-floor)/32])
        colors = piece.getcolors(1)
        if colors and colors[0][1][3] == 255:
            part.update(color='#%02X%02X%02X' % colors[0][1][:3])
        else:
            part.update(color='#FFFFFF', surface=surface(piece), surfaceAxis='XY')
        parts.append(part)
    if not 1 <= len(parts) <= 128:
        raise ValueError((owner, len(parts)))
    return parts


def build(project, output, defaults):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/PortableItems'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = (image.size, image.tobytes())
        if key not in seen:
            slot = FIRST + len(textures)
            prefix = 'CMU3DPortableAlpha' if image.getchannel('A').getextrema()[0] < 255 else 'CMU3DPortableArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for entry in json.loads((HERE / 'portable_items.json').read_bytes()):
        names, rsi, state = entry['owners'], entry['rsi'], entry['state']
        source = dict(type='Sprite', sprite=rsi, state=state, noRot=False, drawdepth='Items')
        for key in names:
            data = defaults[key]
            if (data.get('Sprite') != source or 'Item' not in data or
                    {'RandomSprite', 'GenericVisualizer', 'Stack'}.intersection(data)):
                raise ValueError(key)
        folder = next(project / tree / rsi for tree in ('Content.CMU/Resources/Textures', 'Resources/Textures')
                      if (project / tree / rsi / 'meta.json').is_file())
        path = folder / (state + '.png')
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
            raise ValueError(path)
        with Image.open(path) as handle:
            parts = geometry(entry['profile'], names[0], handle.convert('RGBA'), surface)
        models.append(dict(type='cmu3DModel', id='CMU3DPortableItem' + names[0], status='draft', label=names[0],
                           referenceRsi=rsi, referenceState=state, referencePrototype=names[0], sourcePrototypes=names,
                           sourceDirections=1, placement='surface', useEntityRotation=True, sourceSpriteRotates=True,
                           sourceSpriteOffset='0, 0', parts=parts,
                           spriteStates={state: dict(frames=[dict(parts=copy.deepcopy(parts))], delays=[1])},
                           description='Source-scale ground pose. See SOURCES_PORTABLE_ITEMS.md for inferred depth.'))
    if FIRST + len(textures) - 1 > 65535:
        raise ValueError('Texture atlas exhausted')
    for name, items in [('cmu_portable_items', models), ('cmu_portable_items_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(native_part_bounds(items), sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    import inventory
    root = HERE.parents[1]
    declarations, _, _ = inventory.load_prototypes(root, include_art=False)
    resolver = inventory.Resolver(declarations['entity'])
    owners = [k for row in json.loads((HERE / 'portable_items.json').read_bytes()) for k in row['owners']]
    build(root, root, {k: inventory.component_map(resolver.resolve(k)) for k in owners})
