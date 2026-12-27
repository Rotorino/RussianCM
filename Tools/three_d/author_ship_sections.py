"""CMU14 - missing WeYa and Remedy dropship sections, in the existing hull profile."""
import hashlib
import json
from pathlib import Path
import re

import yaml
from PIL import Image

from author_ship_hulls import box, hull_parts
from surfaces import png_bytes


HERE = Path(__file__).resolve().parent
FIRST = 61447


def build(root, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/ShipSections'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    definitions = json.loads((HERE / 'ship_sections.json').read_bytes())
    models, surfaces, crops, sources = [], [], {}, {}

    def surface(crop):
        key = crop.size, crop.tobytes()
        if key in crops:
            return crops[key]
        index = FIRST + len(surfaces)
        if index >= 65536:
            raise ValueError('Atlas full')
        name = 'CMU3DShipSectionArt' + str(index)
        file = art / (name + '.png')
        file.write_bytes(png_bytes(crop))
        surfaces.append(dict(type='cmu3DSurface', id=name, atlasIndex=index,
                             texture='/' + file.relative_to(resources).as_posix()))
        crops[key] = name
        return name

    for owner, row in definitions.items():
        source = root / row['file']
        if source not in sources:
            text = source.read_bytes()
            if hashlib.sha256(text).hexdigest() != row['prototype']:
                raise ValueError(source)
            # Sprite state is a string. A numeric YAML loader collapses 8_3 into 83.
            sources[source] = {r['id']: r for r in yaml.load(text, Loader=yaml.BaseLoader) if 'id' in r}
        sprite, = [c for c in sources[source][owner]['components'] if c['type'] == 'Sprite']
        state = sprite['state']
        folder = root / row['folder']
        file = folder / (state + '.png')
        if (state != row['state'] or hashlib.sha256(file.read_bytes()).hexdigest() != row['png'] or
                hashlib.sha256((folder / 'meta.json').read_bytes()).hexdigest() != row['meta']):
            raise ValueError(owner)
        with Image.open(file) as sheet:
            image = sheet.convert('RGBA')
        if image.size != (32, 32) or any(image.getchannel('A').histogram()[1:255]):
            raise ValueError(owner)
        parts = hull_parts(image, None)
        if parts.pop()['label'] != 'original hull skin':
            raise ValueError(owner)
        # Two of the Remedy grid cells contain complementary sections. Clip each
        # skin to its actual armor so even their coplanar triangles stay separate.
        for lip in list(parts):
            if not lip['label'].startswith('outer armor lip'):
                continue
            x, y, _ = map(float, lip['min'].split(','))
            u, v, _ = map(float, lip['max'].split(','))
            bounds = tuple(round(32*a) for a in (x+.5, .5-v, u+.5, .5-y))
            crop = image.crop(bounds)
            if crop.getchannel('A').getextrema() != (255, 255):
                raise ValueError((owner, bounds))
            parts.append(box('Hull skin ' + str(len(parts)), (x, y, 2.73), (u, v, 2.75), '#FFFFFF',
                             surface=surface(crop), surfaceAxis='XY'))
        engine = owner.startswith('RMCWeyaEngine') and image.getchannel('A').getextrema() == (255, 255)
        if engine:
            # Neighboring halves share a central spar. Keep the outside open to
            # the service deck, below the existing continuous top armor.
            shell = parts.pop(0)
            if shell['label'] != 'hull shell 0.0':
                raise ValueError(owner)
            color = shell['color']
            x0, x1 = (.4375, .5) if int(state) % 2 == 0 else (-.5, -.4375)
            parts.extend([box('Service deck', (-.5, -.5, 0), (.5, .5, .86), color),
                          box('Engine spine', (x0, -.5, .86), (x1, .5, 2.12), color),
                          box('Engine cover', (-.5, -.5, 2.12), (.5, .5, 2.4), color)])
        if owner == 'CMUCharonsCrucibleShuttlePartDropshipLbTransparent8x3':
            # Stowage below the wing. The rear beam reaches the ground beyond
            # the ammunition crate and the cone, at their original pivots.
            for part in parts:
                if part['label'].startswith('hull shell'):
                    x, y, _ = map(float, part['min'].split(','))
                    part['min'] = f'{x}, {y}, 1.95'
            parts.append(box('Rear wing beam', (-.5, .40625, 0), (.5, .5, 1.95), parts[0]['color']))
        if not 3 <= len(parts) <= 128:
            raise ValueError(owner)
        name = 'WeYa' if owner.startswith('RMCWeya') else 'Remedy'
        label = re.sub('([a-z])([A-Z])', r'\1 \2', owner.removeprefix('RMCWeya')) if name == 'WeYa' else 'section'
        models.append(dict(type='cmu3DModel', id='CMU3DShipHull'+owner, status='draft',
                           label=f'{name} {label} ({state})', referencePrototype=owner,
                           sourcePrototypes=[owner], referenceRsi=row['sprite'], referenceState=state,
                           sourceDirections=1, useEntityRotation=not row['noRot'], parts=parts,
                           description='Original artwork over inferred hull depth. See SOURCES_SHIP_SECTIONS.md.'))
        if engine:
            models[-1]['supportSurface'] = 'Service deck'
    for name, data in [('cmu_ship_sections', models), ('cmu_ship_sections_art', surfaces)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, surfaces


if __name__ == '__main__':
    project = HERE.parents[1]
    build(project, project)
