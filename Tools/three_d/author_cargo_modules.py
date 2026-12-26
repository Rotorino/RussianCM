"""CMU14. Rebuild the map's cargo modules from the original RSI poses."""
import copy
import itertools
import json
from pathlib import Path
from PIL import Image
import yaml
from surfaces import png_bytes

FIRST = 55241
PREFIX = 'CMU3DMapCargo'
MINING = 'CMU14/Structures/CM13/mining.rsi'
HYBRISA = 'CMU14/Structures/Hybrisa/containersextended.rsi'
CHARON = 'CMU14/Structures/CharonsCrucible/contain.rsi'


def panels(frame, rsi, state, surface):
    # The top projection supplies the depth. The shared lower edge of the
    # printed face fixes the feet. Keep the seams on the exact tile boundary.
    ore = state.startswith('orebox_alt_')
    large = rsi == CHARON
    if large:
        back, fold, bottom = 2, 25, 62
        ribs = (3, 5, 11, 13, 19, 21, 27, 29)
        roof = (2, 5, 10, 13, 18, 21, 26, 29)
        rows = (27, 58)
    elif rsi == HYBRISA:
        back, fold, bottom = 21, 40, 61
        edge = 11 if state.endswith('small') else 15
        ribs = (edge, 32 - edge) if edge == 11 else ((edge,) if state.endswith('_l') else (32 - edge,))
        roof = ribs
        rows = (47, 52, 57, 59)
    elif ore:
        back, fold, bottom = 0, 13, 32
        ribs = roof = (8, 23)
        rows = (15, 29)
    else:
        back, fold, bottom = 0, 13, 32
        ribs = roof = (14, 17)
        rows = (20, 30)
    half = (fold - back) / 2
    height = bottom - fold
    result = []

    def attach(label, bounds, low, high, axis):
        left, _, right, _ = bounds
        image = frame.crop(bounds)
        if image.getchannel('A').getextrema() != (255, 255):
            raise ValueError((state, bounds))

        def coord(x, yz):
            return ', '.join(str(v / 32) for v in (x - 16, *yz))

        result.append(dict(label=label, min=coord(left, low), max=coord(right, high),
                           color='#FFFFFF', surface=surface(image), surfaceAxis=axis))

    # Split when the silhouette changes. Never extrude transparent corners.
    def spans(j):
        return tuple((min(run), max(run) + 1)
                     for a, pixels in itertools.groupby(range(32), lambda i: frame.getpixel((i, j))[3])
                     if a for run in [list(pixels)])

    def bands(a, b, cuts):
        ends = [a, *[v for v in cuts if a < v < b], b]
        return zip(ends, ends[1:])

    for start, end in [(back, fold), *bands(fold, bottom, rows)]:
        top = end == fold
        for runs, indices in itertools.groupby(range(start, end), spans):
            js = list(indices)
            a, b = min(js), max(js) + 1
            for x1, x2 in runs:
                for l, r in bands(x1, x2, roof if top else ribs):
                    rect = l, a, r, b
                    i = (l + r - 1) // 2
                    if top:
                        raised = ((i % 8 in (2, 3, 4) and (i >= 8 or not state.endswith('_l'))) if large
                                  else (i < 8 or i >= 23) if ore else (r - l > 3))
                        attach('Roof rib' if raised else 'Lid', rect, (half + back - b, height),
                               (half + back - a, height + (1.25 if raised else .625)), 'XY')
                    else:
                        if large:
                            flush = a < 27 or a >= 58 or i % 8 not in (3, 4)
                        elif ore:
                            flush = a < 15 or a >= 29 or i < 8 or i >= 23
                        elif rsi == HYBRISA:
                            flush = a < 47 or a >= 52
                        else:
                            flush = a < 20 or not 14 <= i < 17
                        label = 'Base rail' if a >= rows[-1] else ('Frame' if flush else 'Recess')
                        inset = 0 if flush else .75
                        attach(label, rect, (inset - half, bottom - b), (half, bottom - a), 'XZ')
    return result


def build(project, output, defaults):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/CargoPanels'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = (image.size, image.tobytes())
        if key not in seen:
            slot = FIRST + len(textures)
            sid = 'CMU3DCargoPanel' + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    for source, components in sorted(defaults.items()):
        sprite = components['Sprite']
        rsi = sprite['sprite']
        rotates = rsi != MINING
        if rsi not in (CHARON, HYBRISA, MINING):
            raise ValueError(source)
        if rotates:
            state = sprite['state']
            expected = dict(type='Sprite', sprite=rsi, state=state, offset='0,0.5')
        else:
            layer, = sprite['layers']
            state = layer['state']
            expected_layer = dict(state=state)
            if state == 'metal_box':
                expected_layer['map'] = ['enum.StorageVisualLayers.Base']
            elif not state.startswith('orebox_alt_'):
                raise ValueError(source)
            expected = dict(type='Sprite', sprite=rsi, layers=[expected_layer], noRot=True)
        if source[-11:-6] == 'Color':
            expected['color'] = '#' + source[-6:]
        folder = project / 'Content.CMU/Resources/Textures' / rsi
        meta = json.loads((folder / 'meta.json').read_bytes())
        if sprite != expected or [v for v in meta['states'] if v['name'] == state] != [dict(name=state)]:
            raise ValueError((source, sprite, expected))
        with Image.open(folder / (state + '.png')) as image:
            frame = image.convert('RGBA')
        if frame.size != (32, 64 if rotates else 32):
            raise ValueError(source)
        parts = panels(frame, rsi, state, surface)
        poses = {state: dict(frames=[dict(parts=copy.deepcopy(parts))], delays=[1])}
        models.append(dict(type='cmu3DModel', id=PREFIX + source, label=source, status='draft',
                           sourcePrototypes=[source], referencePrototype=source, referenceRsi=rsi,
                           referenceState=state, sourceDirections=1, placement='floor',
                           useEntityRotation=rotates, sourceSpriteRotates=rotates,
                           sourceSpriteOffset=sprite.get('offset', '0,0'),
                           description='Original roof, face, and cutouts. Tint follows the sprite. Depth and unseen construction are inferred.',
                           parts=parts, spriteStates=poses))
    for name, items in [('cmu_cargo_modules', models), ('cmu_cargo_panels', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(items, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    import inventory
    root = Path(__file__).resolve().parents[2]
    declarations, _, _ = inventory.load_prototypes(root, include_art=False)
    resolver = inventory.Resolver(declarations['entity'])
    owners = json.loads(Path(__file__).with_name('cargo_module_sources.json').read_bytes())
    build(root, root, {key: inventory.component_map(resolver.resolve(key)) for key in owners})
