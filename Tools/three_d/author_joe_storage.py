"""CMU14. Rebuild the four Charon storage bay shells from their directional views."""
from collections import defaultdict
import itertools
import json
from pathlib import Path

import yaml
from model_yaml import native_part_bounds
from PIL import Image
from surfaces import png_bytes

FIRST = 55831
RSI = 'CMU14/Structures/WorkingJoe/working_joe_storage.rsi'
PREFIX = 'CMUCharonsCrucible'
BAY = PREFIX + 'PropInvulnWorkingJoeLargeStorage'
POOL = PREFIX + 'JoeStorageSpawnerSurvivorLasalle'
STATES = {
    'Empty': [BAY + 'WorkingJoeStorageEmptyAlt', PREFIX + 'MachineryCryopodJoeSeegsonAlt'],
    'BluebagEmpty': [BAY + 'WorkingJoeStorageBluebagEmptyAlt'],
    'Bluebag1': [BAY, PREFIX + 'PropInvulnJoeyBag'],
    'Bluebag2': [BAY + 'WorkingJoeStorageBluebag2Alt'],
}


def state_name(key):
    return 'working_joe_storage_' + key.replace('bagEmpty', 'bag_empty').lower() + '_alt'


def extent(image, y):
    xs = [x for x in range(32) if image.getpixel((x, y))[3]]
    if not xs or len(xs) != xs[-1] - xs[0] + 1:
        raise ValueError(y)
    return xs[0], xs[-1] + 1


def sections(key, y, left, right, front):
    # Coordinates increase from the back towards the viewer on the east-facing frame.
    if y == 4:
        return [('Crown', left, right, front)]
    if y <= 18 or y == 47:
        depth = min(front, 28)
        middle = front if y >= 12 else front - 1
        return [('Post', left, 6, depth), ('Canopy' if y <= 13 else 'Console' if y <= 18 else 'Plinth', 6, 25, middle),
                ('Post', 25, right, depth)]
    rail = min(front, 28)
    if key == 'Empty':
        center = [(7, 9, 23), (9, 22, 18), (22, 24, 23)] if y < 44 else [(7, 24, 25)]
        label = 'Bay recess'
    elif key == 'BluebagEmpty' and y < 30:
        center = [(7, 10, 23), (10, 21, 18), (21, 24, 23)]
        label = 'Vacant harness'
    else:
        taper = 3 if y > 43 else 2 if y < 24 or y > 38 else 1
        center = [(7, 7 + taper, front - 3), (7 + taper, 24 - taper, front), (24 - taper, 24, front - 3)]
        label = 'Folded bag' if key == 'BluebagEmpty' else 'Bag'
    return [('Rail', left, 7, rail), *[(label, *profile) for profile in center], ('Rail', 24, right, rail)]


def cabinet(key, sheet, surface):
    south, north, east, west = [sheet.crop((x, y, x + 32, y + 48))
                                for x, y in [(0, 0), (32, 0), (0, 48), (32, 48)]]
    if (sheet.size != (64, 96) or south.getchannel('A').tobytes() != north.getchannel('A').tobytes() or
            east.getchannel('A').tobytes() != west.transpose(Image.Transpose.FLIP_LEFT_RIGHT).getchannel('A').tobytes()):
        raise ValueError(key)
    strips = defaultdict(list)
    for y in range(4, 48):
        left, right = extent(south, y)
        back, front = extent(east, y)
        panels = sections(key, y, left, right, front)
        if max(item[3] for item in panels) != front:
            raise ValueError((key, y, front))
        strips['Rear grille', left, right, back, 14, 1].append(y)
        for label, x0, x1, tip in panels:
            strips[label, x0, x1, 14, tip, 0].append(y)
        # A quarter-pixel trim follows the outside of the posts and the overhanging bag.
        # The two side textures differ, even on otherwise symmetric silhouettes.
        sides = []
        for end in sorted(set(v[3] for v in panels)):
            xs = [(a, b) for _, a, b, tip in panels if tip >= end]
            lo, hi = min(x[0] for x in xs), max(x[1] for x in xs)
            if sides and sides[-1][:2] == (lo, hi):
                sides.pop()
            sides.append((lo, hi, end))
        start = back
        for lo, hi, end in sides:
            strips['Side trim', lo - .25, lo, start, end, 2].append(y)
            strips['Side trim', hi, hi + .25, start, end, 3].append(y)
            start = end
    parts = []
    for (label, x0, x1, back, front, direction), ys in strips.items():
        for _, rows in itertools.groupby(enumerate(ys), key=lambda pair: pair[1] - pair[0]):
            span = [row for _, row in rows]
            top, bottom = span[0], span[-1] + 1
            if direction == 0:
                image = south.crop((x0, top, x1, bottom))
            elif direction == 1:
                image = north.crop((31 - x1, top, 31 - x0, bottom)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            elif direction == 2:
                image = east.crop((back, top, front, bottom))
            else:
                image = west.crop((32 - front, top, 32 - back, bottom)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if image.getchannel('A').getextrema() != (255, 255):
                raise ValueError((key, label, direction))
            parts.append(dict(label=label, color='#FFFFFF', surface=surface(image),
                              surfaceAxis='XZ' if direction < 2 else 'YZ',
                              min=[(x0 - 16)/32, (16 - front)/32, (48 - bottom)/32],
                              max=[(x1 - 16)/32, (16 - back)/32, (48 - top)/32]))
    return parts


def build(project, output, defaults):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/JoeStorage'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = (image.size, image.tobytes())
        if key not in seen:
            slot = FIRST + len(textures)
            prefix = 'CMU3DJoeStorageArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    folder = project / 'Content.CMU/Resources/Textures' / RSI
    meta = json.loads((folder / 'meta.json').read_bytes())
    if meta['size'] != dict(x=32, y=48):
        raise ValueError(meta['size'])
    choices = {state_name(key): '' for key in ['Bluebag1', 'Bluebag2']}
    if defaults[POOL]['RandomSprite']['available'] != [dict(bag=choices)]:
        raise ValueError(POOL)
    for key, owners in STATES.items():
        state = state_name(key)
        if dict(name=state, directions=4) not in meta['states']:
            raise ValueError(state)
        for owner in owners:
            sprite = defaults[owner]['Sprite']
            if (sprite.get('sprite') != RSI or sprite.get('state') != state or not sprite.get('noRot') or
                    sprite.get('offset') != '0,0.25' or 'layers' in sprite or 'RandomSprite' in defaults[owner]):
                raise ValueError(owner)
        with Image.open(folder / (state + '.png')) as handle:
            parts = cabinet(key, handle.convert('RGBA'), surface)
        model = dict(type='cmu3DModel', id='CMU3DJoeStorage' + key, status='draft',
                     label='Working Joe storage ' + key, sourcePrototypes=owners, referencePrototype=owners[0],
                     referenceRsi=RSI, referenceState=state, sourceDirections=4, parts=parts,
                     description='Four directional prints on a contoured storage shell. See SOURCES_JOE_STORAGE.md.')
        if state in choices:
            model.update(randomSpritePrototypes=[POOL], randomSpriteLayer='bag')
        models.append(model)
    for name, items in [('cmu_joe_storage', models), ('cmu_joe_storage_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(native_part_bounds(items), sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    import inventory
    root = Path(__file__).resolve().parents[2]
    declarations, _, _ = inventory.load_prototypes(root, include_art=False)
    resolver = inventory.Resolver(declarations['entity'])
    names = [POOL] + [owner for group in STATES.values() for owner in group]
    build(root, root, {k: inventory.component_map(resolver.resolve(k)) for k in names})
