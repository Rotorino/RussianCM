"""CMU14. Build the exact opaque runs of loose items at the source pixel scale."""
import copy
import itertools
import json
from pathlib import Path

from PIL import Image
import yaml
from surfaces import png_bytes
from loose_item_states import BOTTLE, NAIL, PACK, TRAP, PREFIX, SOURCES, startup

FIRST = 55623


def profile(owner, state, x, y):
    # Cross sections in pixels, measured from the contact plane.
    if owner == NAIL:
        if y >= 22 and x >= 17:
            return 'Magazine', 1, 4 if x in (17, 21) else 4.5
        if y >= 21:
            return 'Heel', 1, 4
        if y >= 15:
            if x <= 8:
                return 'Grip', .5, 4.5
            if x < 16:
                return 'Trigger guard', 1.5, 3.5
            return 'Foregrip', .5, 4.5
        if x >= 25:
            return 'Nose', 1, 4
        if y < 9:
            return 'Rail', .75, 4.25
        if y >= 12:
            return 'Lower frame', .5, 4.5
        return 'Receiver', 0, 5
    if owner == TRAP:
        folded = state == 'yauttrap0'
        if abs(x - 16) <= 1 and y < 21:
            return 'Hinge', 0, 4 if folded else 2
        if y >= 25:
            return 'Feet', 0, 2
        if y >= 22 and abs(x - 16) <= 2:
            return 'Catch', 0, 2.5
        return 'Arms', 0, 3.5 if folded else 1.5
    if owner == PACK:
        if state == 'icon':
            if x < 11:
                return 'End band', .5, 4
            if x in (12, 13, 18, 19):
                return 'Raised strap', 0, 5
            return 'Wrapped body', .25, 4.5
        if y in (12, 13, 16, 17):
            return 'Strap', 0, 4.5
        if 14 <= x < 18 and 14 <= y < 16:
            return 'Indicator', .25, 5
        return 'Body', .25, 4
    if x < 12 or y < 9:
        return 'Wick' if x >= 9 or state == 'icon' else 'Flame', 2, 4
    if y < 11:
        return 'Neck', 1.25, 4.75
    if y in (11, 25):
        return 'Shoulder' if y == 11 else 'Base', .75, 5.25
    radius = (2, 2.625, 3, 3, 3, 2.625, 2)[x - 12]
    return 'Bottle', 3 - radius, 3 + radius


def solid(owner, state, frame, surface):
    parts = []
    def spans(y):
        def shape(x):
            alpha = frame.getpixel((x, y))[3]
            if alpha not in (0, 255) and owner != TRAP:
                raise ValueError((owner, state, x, y))
            return profile(owner, state, x, y) if alpha else None
        return tuple((min(xs), max(xs) + 1, shape_id)
                     for shape_id, group in itertools.groupby(range(32), shape)
                     if shape_id for xs in [list(group)])

    def pos(i, j, z):
        return ', '.join(str(v / 32) for v in (i - 16, 16 - j, z))

    for runs, group in itertools.groupby(range(32), spans):
        lines = list(group)
        top, bottom = lines[0], lines[-1] + 1
        for left, right, (label, low, high) in runs:
            image = frame.crop((left, top, right, bottom))
            parts.append(dict(label=label, min=pos(left, bottom, low), max=pos(right, top, high),
                              color='#FFFFFF', surface=surface(image), surfaceAxis='XY'))
    if not 1 <= len(parts) <= 128:
        raise ValueError((owner, state, len(parts)))
    return parts


def build(project, output, defaults):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/LooseItems'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = (image.size, image.tobytes())
        if key not in seen:
            slot = FIRST + len(textures)
            prefix = 'CMU3DTrapAlpha' if image.getchannel('A').getextrema()[0] < 255 else 'CMU3DLooseItemArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for owner, (rsi, states) in SOURCES.items():
        folder = next(project / tree / rsi for tree in ('Content.CMU/Resources/Textures', 'Resources/Textures')
                      if (project / tree / rsi / 'meta.json').is_file())
        meta = json.loads((folder / 'meta.json').read_bytes())
        by_name = {row['name']: row for row in meta['states']}
        poses = {}
        for state in states:
            row = by_name[state]
            if row.get('directions', 1) != 1:
                raise ValueError(row)
            delays, = row.get('delays', [[1]])
            with Image.open(folder / (state + '.png')) as handle:
                sheet = handle.convert('RGBA')
            if owner == NAIL and state == 'icon':
                with Image.open(folder / 'base.png') as base, Image.open(folder / 'mag-0.png') as load:
                    if Image.alpha_composite(base.convert('RGBA'), load.convert('RGBA')).tobytes() != sheet.tobytes():
                        raise ValueError('Loaded nailgun no longer matches its icon')
            frames = []
            for i in range(len(delays)):
                x, y = i * 32 % sheet.width, i * 32 // sheet.width * 32
                if y + 32 > sheet.height or sheet.width % 32:
                    raise ValueError((state, sheet.size))
                frame = sheet.crop((x, y, x + 32, y + 32))
                frames.append(dict(parts=solid(owner, state, frame, surface)))
            poses[state] = dict(frames=frames, delays=delays)
        first = states[0]
        model = dict(type='cmu3DModel', id=PREFIX + owner, label=owner, status='draft',
                     sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                     referenceState=first, sourceDirections=1, placement='surface',
                     useEntityRotation=True, sourceSpriteRotates=True, sourceSpriteOffset='0, 0',
                     description='Ground pose at the source pixel scale. Relief and hidden surfaces are inferred.',
                     parts=copy.deepcopy(poses[first]['frames'][0]['parts']), spriteStates=poses)
        if startup(model, defaults[owner], {}) != (first, None):
            raise ValueError((owner, startup(model, defaults[owner], {})))
        models.append(model)
    for name, items in [('cmu_loose_items', models), ('cmu_loose_items_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(items, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    import inventory
    root = Path(__file__).resolve().parents[2]
    declarations, _, _ = inventory.load_prototypes(root, include_art=False)
    resolver = inventory.Resolver(declarations['entity'])
    build(root, root, {key: inventory.component_map(resolver.resolve(key)) for key in SOURCES})
