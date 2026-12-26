"""CMU14. Rebuild grounded shotgun handfuls from the original count frames."""
import copy
import json
from pathlib import Path

from PIL import Image
import yaml
from surfaces import png_bytes
from shotgun_handfuls import RSI, SHELLS, SOURCE, pose

FIRST = 55577
PREFIX = 'CMU3DHandful'


def shell_parts(frames, count, surface):
    # The outer column of adjacent shells is shared in the RSI. Give it to
    # the later shell. Use the three-shell underlay beneath the cross pieces.
    lower = frames[count - 1].copy()
    if count >= 4:
        # Only the covered area comes from the underlay. Exposed hulls can
        # change color between count frames, including incendiary buckshot.
        covered = (12, 7, 24, 12 if count == 4 else 16)
        lower.paste(frames[2].crop(covered), covered)
    parts = []

    def shell(image, x, y, across=False, clip_left=0, clip_right=0):
        axis = 4 if across else 0
        for begin, end, label in [(0, 8, 'Hull'), (8, 11, 'Head'), (11, 12, 'Rim')]:
            for left, right, radius in [(0, 1, 1.25), (1, 4, 2), (4, 5, 1.25)]:
                l, r = max(left, clip_left), min(right, 5 - clip_right)
                if l >= r:
                    if across or begin:
                        continue
                    # Outside shells start a row below the central hull.
                    l, r = left, right
                    length = 1
                else:
                    length = end - begin
                rect = ((x + begin, y + 5 - r, x + end, y + 5 - l) if across else
                        (x + l, y + begin, x + r, y + begin + length))
                strip = image.crop(rect)
                if strip.getchannel('A').getextrema() != (255, 255):
                    raise ValueError((count, rect))
                a, b, c, d = rect
                def coord(i, j, z):
                    return ', '.join(str(v / 32) for v in (i - 16, 16 - j, z))
                parts.append(dict(label=label, min=coord(a, d, axis + 2 - radius),
                                  max=coord(c, b, axis + 2 + radius + (.25 if label == 'Rim' else 0)),
                                  color='#FFFFFF', surface=surface(strip), surfaceAxis='XY'))

    shell(lower, 13, 10, clip_left=int(count >= 2), clip_right=int(count >= 3))
    if count >= 2:
        shell(lower, 9, 11)
    if count >= 3:
        shell(lower, 17, 11)
    if count >= 4:
        shell(frames[count - 1], 12, 7, across=True, clip_left=int(count == 5))
    if count == 5:
        shell(frames[4], 12, 11, across=True)
    return parts


def build(project, output, defaults):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/Handfuls'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = (image.size, image.tobytes())
        if key not in seen:
            slot = FIRST + len(textures)
            sid = 'CMU3DHandfulArt' + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    folder = project / 'Resources/Textures' / RSI
    meta = json.loads((folder / 'meta.json').read_bytes())
    for source, components in sorted(defaults.items()):
        stack = components['Stack']
        names = stack['layerStates'][1:]
        layer, = components['Sprite']['layers']
        first, reason = pose(project, components, {}, layer, names)
        if reason or first != names[-1] or any(
                [s for s in meta['states'] if s['name'] == key] != [dict(name=key)] for key in names):
            raise ValueError((source, reason))
        frames = []
        for key in names:
            with Image.open(folder / (key + '.png')) as image:
                frames.append(image.convert('RGBA'))
        poses = {}
        for i, key in enumerate(names, 1):
            parts = shell_parts(frames, i, surface)
            poses[key] = dict(frames=[dict(parts=parts)], delays=[1])
        models.append(dict(type='cmu3DModel', id=PREFIX + source, label=source, status='draft',
                           sourcePrototypes=[source], referencePrototype=source, referenceRsi=RSI,
                           referenceState=first, sourceDirections=1, placement='surface',
                           useEntityRotation=True, sourceSpriteRotates=True, sourceSpriteOffset='0, 0',
                           description='Individual hulls and stepped rims follow each stock count. Relief is inferred.',
                           parts=copy.deepcopy(poses[first]['frames'][0]['parts']), spriteStates=poses))
    for name, items in [('cmu_shotgun_handfuls', models), ('cmu_shotgun_handfuls_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(items, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    import inventory
    root = Path(__file__).resolve().parents[2]
    declarations, _, _ = inventory.load_prototypes(root, include_art=False)
    resolver = inventory.Resolver(declarations['entity'])
    owners = [row['id'] for row in inventory.load_yaml((root / SOURCE).read_text(encoding='utf-8'))
              if row.get('type') == 'entity' and row['id'].startswith('CMShellShotgun')]
    sources = {key: inventory.component_map(resolver.resolve(key)) for key in owners}
    build(root, root, {k: v for k, v in sources.items() if v['Stack']['stackType'] in SHELLS})
