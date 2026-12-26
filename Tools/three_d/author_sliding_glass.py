"""CMU14 - rebuild the four-facing glass door in place, retaining its counter contact ID."""
import copy
import json
from pathlib import Path

import yaml
from PIL import Image

from inventory import component_map, load_yaml
from surfaces import png_bytes

RSI = '_RMC14/Structures/Doors/Windoors/windoor.rsi'
PROTOTYPE = 'CMWindoor'
MODEL = 'CMU3DWindoor'
INVERSE = (None, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270, Image.Transpose.ROTATE_90)
BASE = ('closed', 'opening', 'open', 'closing')
FIRST = 54586


def build(root, output, previous):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/SlidingGlass'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    proto = root / 'Resources/Prototypes/_RMC14/Entities/Structures/Doors/Windoors/windoor.yml'
    defs = {e['id']: e for e in load_yaml(proto.read_text('utf8')) if e['type'] == 'entity'}
    entity = defs[PROTOTYPE]
    if entity['parent'] != 'CMBaseWindoor' or component_map(entity)['Sprite']['sprite'] != RSI:
        raise ValueError('Check the glass door source')
    base = component_map(defs['CMBaseWindoor'])
    if base['Fixtures']['fixtures']['fix1']['shape']['bounds'] != '-0.49,-0.49,0.49,-0.36':
        raise ValueError('Check the door track')
    folder = root / 'Resources/Textures' / RSI
    meta = json.loads((folder / 'meta.json').read_bytes())
    textures, images, states = [], {}, {}

    def surface(image):
        identity = image.size, image.tobytes()
        if identity not in images:
            index = FIRST + len(textures)
            sid = f'CMU3DSlidingGlass{index}'
            path = art / (sid + '.png')
            path.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=index,
                                 texture='/' + path.relative_to(resources).as_posix()))
            images[identity] = sid
        return images[identity]

    def relief(frame, facing, name):
        # Keep source silhouettes in the existing 1.32-tile-high frame.
        # The cardinal side sprites are five pixels thick. Their concealed height is inferred.
        top = 13 if facing < 2 else 27
        bounds = frame.getbbox()
        if not bounds:
            return []
        left, y, right, b = bounds
        if name not in BASE:
            # The status lamps and transient effects are independent visible layers.
            spans = [(left, right, .045)]
            top = min(top, y)
        else:
            if y != top or b != 32:
                raise ValueError((name, facing, bounds))
            # Recess the glass, keep stiles and the fixed cassette proud.
            edge = 21 if facing < 2 else 14
            if facing == 3:
                edge = 32 - edge
            cuts = sorted({x for x in [left, left+1, edge, edge+1, right-1, right] if left <= x <= right})
            spans = []
            for x0, x1 in zip(cuts, cuts[1:]):
                fixed = x0 >= edge if facing != 3 else x1 <= edge+1
                thickness = .13 if x1-x0 == 1 else .094 if fixed else .046
                spans.append((x0, x1, thickness))
        parts = []
        for x0, x1, thickness in spans:
            strip = frame.crop((x0, y, x1, b))
            if not strip.getbbox():
                continue
            texture = surface(strip)
            z0 = round(.04 + (32-b) * 1.28 / (32-top), 7)
            z1 = round(.04 + (32-y) * 1.28 / (32-top), 7)
            y0, y1 = round(-.425 - thickness/2, 7), round(-.425 + thickness/2, 7)
            # Use the material in the label so the saved-scene cache separates opposing faces.
            parts.append(dict(label=texture, min=f'{x0/32-.5}, {y0}, {z0}',
                              max=f'{x1/32-.5}, {y1}, {z1}', color='#FFFFFF',
                              surface=texture, surfaceAxis='XZ'))
        return parts

    for entry in meta['states']:
        state = entry['name']
        sheet = Image.open(folder / (state + '.png')).convert('RGBA')
        count = entry.get('directions', 1)
        times = entry.get('delays', [[1]] * count)
        if count not in (1, 4) or len(times) != count or sheet.width % 32:
            raise ValueError(state)
        cursor = 0
        for facing, delays in enumerate(times):
            frames = []
            for delay in delays:
                x = (cursor % (sheet.width//32)) * 32
                y = (cursor // (sheet.width//32)) * 32
                if y + 32 > sheet.height or delay <= 0:
                    raise ValueError(state)
                tile = sheet.crop((x, y, x+32, y+32))
                if facing:
                    tile = tile.transpose(INVERSE[facing])
                frames.append(dict(parts=relief(tile, facing, state)))
                cursor += 1
            key = f'{RSI}/{facing}/{state}' if facing else state
            states[key] = dict(frames=frames, delays=delays)
    model = dict(type='cmu3DModel', id=MODEL, label='Sliding glass windoor', sourcePrototypes=[PROTOTYPE],
                 status='draft', referencePrototype=PROTOTYPE, referenceRsi=RSI, referenceState='closed',
                 sourceDirections=4, useEntityRotation=True, perLayerAirlockFacing=True, airlockLayers=states,
                 description='The door sprite owns its four directions and animation clock. '
                             'Geometry stays on the fixture strip. Depth and glass height are inferred.',
                 parts=copy.deepcopy(states['closed']['frames'][0]['parts']))
    source = previous.read_bytes()
    newline = b'\r\n' if b'\r\n' in source else b'\n'
    marker = b'  id: CMU3DWindoor' + newline
    if source.count(marker) != 1:
        raise ValueError('Expected the original glass door exactly once')
    i = source.index(marker)
    start = source.rindex(b'- type: cmu3DModel', 0, i)
    end = source.find(newline + b'- type:', i)
    end = len(source) if end < 0 else end + len(newline)
    encoded = yaml.safe_dump([model], sort_keys=False, width=110).encode().replace(b'\n', newline)
    (world / 'garrison_interiors.yml').write_bytes(source[:start] + encoded + source[end:])
    (world / 'cmu_sliding_glass_art.yml').write_bytes(yaml.safe_dump(textures, sort_keys=False).encode())
    return model, textures


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    build(project, project, project / 'Content.CMU/Resources/ThreeD/Prototypes/World/garrison_interiors.yml')
