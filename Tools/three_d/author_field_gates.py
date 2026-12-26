"""CMU14 chain-link gates and black inflatable doors from the source RSI."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json

from PIL import Image
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

BLUE = 'CMUFenceSlimBlueDoor'
DARK = 'RMCFenceDoorDark'
ZIP = 'CMUInflatableDoorBlack'
FLAT = 'CMUInflatableDoorBrokenBlack'
SHEETS = {
    BLUE: 'CMU14/Structures/CM13/CMUFenceSlimBlueDoor.rsi',
    DARK: '_RMC14/Structures/Doors/fence_doors/dark_fence_door.rsi',
    ZIP: 'CMU14/Structures/CM13/inflatable_black.rsi',
}
OUTPUT = 'colony_architecture_field_gates.yml'
FOLDER = 'Textures/CMU14/ThreeD/FieldGates'
NOTE = 'Models/CMU14/Garrison/SOURCES_FIELD_GATES.md'
FIRST = 53244


def pose_id(owner, pose):
    return 'CMU3DField' + owner + pose


def elevation(frame, owner, state, tint, surface):
    parts = []
    if owner in (BLUE, DARK):
        # CMU14 - the wire, crossbars and posts have distinct depths.
        for l, t, r, b, crop in opaque_rects(frame):
            post = r <= 4 or l >= 28
            rail = b - t >= 2 or r - l >= 7
            radius = .079 if post else .045 if rail else .017
            label = 'Gate post' if post else 'Crossbar' if rail else 'Chain link'
            parts.append(box(f'{label} {l}.{t}', (l/32-.5, -radius, (32-b)/24),
                             (r/32-.5, radius, (32-t)/24), tint,
                             surface=surface(crop), surfaceAxis='XZ'))
        return parts

    # CMU14 - the open graphic has a folded membrane on the ground.
    # A vertical extrusion of that strip would block the open passage.
    flat = owner == FLAT
    for x in range(0, 32, 4):
        foot = flat or (state == 'open' and 8 <= x < 24)
        for l, t, r, b, crop in opaque_rects(frame.crop((x, 0, x+4, 32))):
            lo, hi = (x+l)/32-.5, (x+r)/32-.5
            if foot:
                bottom, top = (0., .042) if flat else (0., .028)
                low, high = (lo, (32-b)/32-.18, bottom), (hi, (32-t)/32-.18, top)
            else:
                depth = .15 if x in (4, 8, 20, 24) else .11
                low, high = (lo, -depth, (32-b)*2.6/32), (hi, depth, (32-t)*2.6/32)
            parts.append(box(f'Membrane {x+l}.{t}', low, high, tint,
                             surface=surface(crop), surfaceAxis='XY' if foot else 'XZ'))
    return parts


def author(source, destination, check=False):
    resources = destination / 'Content.CMU/Resources'
    surfaces, models, credits = {}, [], []

    def put(file, data):
        if check:
            if file.read_bytes() != data:
                raise ValueError(f'Outdated field gate resource {file}')
        else:
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(data)

    def surface(crop):
        assert crop.getchannel('A').getextrema() == (255, 255)
        key = 'CMU3DFieldGateArt' + sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
        if key not in surfaces:
            name = f'{FOLDER}/{key}.png'
            buffer = BytesIO()
            crop.save(buffer, format='PNG')
            put(resources / name, buffer.getvalue())
            surfaces[key] = dict(type='cmu3DSurface', id=key, atlasIndex=FIRST+len(surfaces),
                                 texture='/'+name)
        return key

    for owner, rsi in SHEETS.items():
        root = source / ('Content.CMU/Resources' if rsi.startswith('CMU14/') else 'Resources')
        folder = root / 'Textures' / rsi
        meta = json.loads((folder / 'meta.json').read_bytes())
        assert meta['size'] == {'x': 32, 'y': 32}
        states = {q['name']: q for q in meta['states']}
        credits.append(f"{rsi}  \n{meta['license']}. {meta['copyright']}")
        tint = '#8D93A1' if owner == BLUE else '#FFFFFF'
        gate = owner != ZIP
        animated = {}
        for state in (('closed', 'open', 'opening', 'closing') if gate else ('closed', 'open')):
            record = states[state]
            count = record.get('directions', 1)
            assert count == (4 if gate else 1)
            delays = record.get('delays', [[1]]*count)
            assert all(d == delays[0] for d in delays)
            image = Image.open(folder / (state+'.png')).convert('RGBA')
            frames = []
            for number in range(len(delays[0])):
                y, x = divmod(number, image.width//32)
                frame = image.crop((x*32, y*32, x*32+32, y*32+32))
                parts = elevation(frame, owner, state, tint, surface)
                assert 1 <= len(parts) <= 128
                frames.append(dict(parts=parts))
            animated[state] = dict(frames=frames, delays=delays[0])
        for pose, other in [('Closed', 'Open'), ('Open', 'Closed')]:
            state = pose.lower()
            model = dict(type='cmu3DModel', id=pose_id(owner, pose), label=owner+' '+state,
                         status='draft', sourcePrototypes=[owner] if pose=='Closed' else [],
                         referencePrototype=owner, referenceRsi=rsi, referenceState=state,
                         referenceTint=tint, bakedSpriteTint=tint, sourceDirections=count,
                         doorState=pose, alternateDoorModel=pose_id(owner, other),
                         parts=deepcopy(animated[state]['frames'][0]['parts']),
                         description='See SOURCES_FIELD_GATES.md for original art and inferred depth.')
            if gate:
                duration = 1.2 if owner == BLUE else .5
                model.update(doorSpriteStates=deepcopy(animated),
                             doorAnimationDurations=dict(opening=duration, closing=duration))
            else:
                model.update(useEntityRotation=True)
            models.append(model)
        if not gate:
            frame = Image.open(folder / 'door_popped.png').convert('RGBA')
            assert frame.size == (32, 32)
            models.append(dict(type='cmu3DModel', id=pose_id(FLAT, 'Flat'),
                               label='Popped black inflatable door', status='draft',
                               sourcePrototypes=[FLAT], referencePrototype=FLAT, referenceRsi=rsi,
                               referenceState='door_popped', sourceDirections=1, useEntityRotation=True,
                               parts=elevation(frame, FLAT, 'door_popped', tint, surface),
                               description='Folded on the deck. See SOURCES_FIELD_GATES.md.'))

    blob = yaml.safe_dump([*models, *surfaces.values()], sort_keys=False, width=110)
    put(resources / 'ThreeD/Prototypes/World' / OUTPUT, blob.encode())
    attribution = '\n\n'.join(credits)+'\n'
    put(resources / FOLDER / 'LICENSE.txt', attribution.encode())
    text = ('# Field gates and black inflatable doors\n\n'
            'Chain link uses the south elevation rotated with the door. The gate follows the live '
            'base layer for each frame. The source tint is applied once. Height follows the slim '
            'fence, with inferred post, rail and wire depths. Rear surfaces use the same artwork. '
            'The one-direction inflatable uses stable open and closed poses. The open threshold '
            'and ruptured sheet lie on the deck. Their thickness is inferred.\n\n')
    put(resources / NOTE, (text+attribution).encode())
    return models, surfaces


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    author(bm.ROOT, bm.ROOT, parser.parse_args().check)
