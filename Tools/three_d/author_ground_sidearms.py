"""CMU14 - rebuild the ground views from the stock RSI and appearance inputs."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_portable_items import partition
from ground_sidearms import composite, saved_sidearm
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 60044
# CMU14: the next atlas range belongs to other fixtures. Append the M77
# slide art separately so existing sidearm textures retain their IDs.
SLIDE_FIRST = 63382


def geometry(image, surface, cylinder):
    # Breadth is inferred from the stock silhouette rather than a uniform slab.
    pixels = {(x, y) for x in range(32) for y in range(32) if image.getpixel((x, y))[3]}
    left, top, right, bottom = image.getbbox()
    grid = {}
    for x, y in pixels:
        u, v = (x+.5-left)/(right-left), (y+.5-top)/(bottom-top)
        def run(dx, dy):
            n = 1
            while (x+n*dx, y+n*dy) in pixels:
                n += 1
            return n
        edge = min(run(1, 0), run(-1, 0), run(0, 1), run(0, -1))
        if v > .53 and u < .47:
            label, depth = 'Grip', 3.25
        elif cylinder and .21 < u < .57 and .12 <= v < .54:
            label, depth = 'Cylinder', 4
        elif v < .42:
            label, depth = 'Upper body', 2.5 if u < .81 else 2.25
        elif edge == 1:
            label, depth = 'Trim', 1.25
        else:
            label, depth = 'Frame', 2.25
        if edge == 1 and depth > 2:
            depth -= .5
        grid[x, y] = label, depth
    peak = max(v[1] for v in grid.values())
    rows = list(partition(grid))
    cols = [(y, x, b, r, style) for x, y, r, b, style in
            partition({(y, x): style for (x, y), style in grid.items()})]
    def vector(*values):
        return ','.join(format(v, '.8g') for v in values)
    parts = []
    for x, y, r, b, (label, depth) in min((rows, cols), key=len):
        crop = image.crop((x, y, r, b))
        part = dict(label=label, min=vector((x-16)/32, (16-b)/32, (peak-depth)/64),
                    max=vector((r-16)/32, (16-y)/32, (peak+depth)/64))
        colors = crop.getcolors(1)
        if colors and colors[0][1][3] == 255:
            part.update(color='#%02X%02X%02X' % colors[0][1][:3])
        else:
            part.update(color='#FFFFFF', surface=surface(crop), surfaceAxis='XY')
        parts.append(part)
    if not 1 <= len(parts) <= 128:
        raise ValueError('Sidearm part count')
    return parts


def build(project, output, defaults):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/GroundSidearms'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = next(slots)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DSidearmArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    slots = iter(range(FIRST, 60469))
    deferred = []
    for owner, record in json.loads((HERE / 'ground_sidearms.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder / file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner, file))
        states = {}
        for state in record['states']:
            if folder.name == 'm77.rsi' and state in ('bolt-open', 'mag-0'):
                deferred.append((states, folder, state))
                states[state] = None
                continue
            parts = geometry(composite(folder, state), surface, 'icon' not in record['states'])
            states[state] = dict(frames=[dict(parts=parts)], delays=[1])
        model = dict(type='cmu3DModel', id='CMU3DMapSidearm'+owner, status='draft', label=owner,
                     referencePrototype=owner, sourcePrototypes=[owner], sourceDirections=1,
                     referenceRsi=record['rsi'], sourceSpriteOffset='0,0', sourceSpriteRotates=True,
                     placement='surface', useEntityRotation=True, spriteStates=states,
                     description='Stock ground layers. Depth inferred from the silhouette. See SOURCES_GROUND_SIDEARMS.md.')
        state, reason = saved_sidearm(model, defaults[owner], {})
        if reason or state not in states:
            raise ValueError((owner, reason, state))
        model.update(referenceState=state)
        models.append(model)
    slots = iter(range(SLIDE_FIRST, 65536))
    for states, folder, state in deferred:
        parts = geometry(composite(folder, state), surface, False)
        states[state] = dict(frames=[dict(parts=parts)], delays=[1])
    for model in models:
        model['parts'] = copy.deepcopy(model['spriteStates'][model['referenceState']]['frames'][0]['parts'])
    for name, data in [('cmu_ground_sidearms', models), ('cmu_ground_sidearms_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    import inventory
    root = HERE.parents[1]
    definitions, _, _ = inventory.load_prototypes(root, include_art=False)
    resolver = inventory.Resolver(definitions['entity'])
    names = json.loads((HERE / 'ground_sidearms.json').read_bytes())
    build(root, root, {k: inventory.component_map(resolver.resolve(k)) for k in names})
