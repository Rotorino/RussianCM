"""Regenerate the Banerjee's Canal overhead cable trays from the original CM14 RSI."""
from pathlib import Path
from copy import deepcopy
import json

import yaml
from PIL import Image
from surfaces import png_bytes

# CMU14 - preserve the authored orientation, notches, cross straps and capped ends.
RSI = '_RMC14/Structures/overhead_lattice_hybrisa.rsi'
STRAIGHT = {
    'Horizontal5D': ('lattice5_d', (7, 15)),
    'Horizontal6D': ('lattice6_d', (14, 22)),
    'Vertical1B': ('lattice1_b', (7, 15)),
    'Vertical1C': ('lattice1_c', (7, 15)),
    'Vertical2B': ('lattice2_b', (12,)),
    'Vertical2C': ('lattice2_c', (12, 20, 28)),
    'Vertical3B': ('lattice3_b', (8, 16)),
    'Vertical3C': ('lattice3_c', (8, 16)),
}


def spans(name, straps):
    # Source pixels, exclusive far edges. The underside projects the same material.
    if name.startswith('Horizontal'):
        end = 23 if name == 'Horizontal5D' else 32
        if end == 23:
            yield 'closed tip', (23, 5, 25, 27), .12
            yield 'return lip', (25, 6, 26, 26), .10
        yield 'north flange', (0, 5, end, 10), .12
        yield 'south flange', (0, 21, end, 27), .12
        start = 0
        for stop in (*straps, end):
            if start < stop:
                yield 'yellow cable', (start, 10, stop, 11), .078
                yield 'braided channel', (start, 11, stop, 20), .061
                yield 'blue cable', (start, 20, stop, 21), .078
            if stop < end:
                yield 'clamp', (stop, 10, stop + 4, 21), .103
                start = stop + 4
        return
    top, bottom = 0, 32
    if name.startswith('Vertical1'):
        bottom = 23
        yield 'south sill', (6, 23, 26, 27), .12
        yield 'return lip', (7, 27, 25, 28), .10
    if name.startswith('Vertical2'):
        top = 10
        yield 'north sill', (6, 7, 26, 10), .12
        yield 'return lip', (7, 6, 25, 7), .10
    yield 'west flange', (6, top, 11, bottom), .12
    yield 'east flange', (21, top, 26, bottom), .12
    start = top
    for stop in (*straps, bottom):
        if start < stop:
            yield 'cable channel', (11, start, 21, stop), .071 if name.endswith('B') else .064
        if stop < bottom:
            yield 'clamp', (11, stop, 21, stop + 4), .103
            start = stop + 4


def build(root, output):
    source = root / 'Resources/Textures' / RSI
    meta = json.loads((source / 'meta.json').read_bytes())
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    folder = resources / 'Textures/CMU14/ThreeD/CanalCableTrays'
    world.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    models, art, textures = [], [], {}
    for name, (state, straps) in STRAIGHT.items():
        if {'name': state} not in meta['states']:
            raise ValueError(state)
        image = Image.open(source / (state + '.png')).convert('RGBA')
        if image.size != (32, 32):
            raise ValueError(image.size)
        used = set()
        parts = []
        for label, rect, depth in spans(name, straps):
            x, y, r, b = rect
            strip = image.crop(rect)
            cells = {(u, v) for u in range(x, r) for v in range(y, b)}
            if not cells or cells & used or strip.getchannel('A').getextrema() != (255, 255):
                raise ValueError((name, rect))
            used.update(cells)
            data = png_bytes(strip)
            if data not in textures:
                index = 54480 + len(textures)
                if index >= 54560:
                    raise ValueError('Cable tray texture range exhausted')
                sid = 'CMU3DCanalSteel' + str(index)
                path = folder / (sid + '.png')
                path.write_bytes(data)
                textures[data] = sid
                art.append(dict(type='cmu3DSurface', id=sid, atlasIndex=index,
                                texture='/' + path.relative_to(resources).as_posix()))
            parts.append(dict(label=label, color='#FFFFFF', surface=textures[data], surfaceAxis='XY',
                              min=f'{x/32-.5}, {.5-b/32}, {2.88-depth/2:.5f}',
                              max=f'{r/32-.5}, {.5-y/32}, {2.88+depth/2:.5f}'))
        if len(used) != image.getchannel('A').histogram()[255]:
            raise ValueError('Uncovered source pixels')
        pid = 'RMCOverheadLattice' + name
        models.append(dict(type='cmu3DModel', id='CMU3DOverheadLattice' + name, status='draft',
                           label='Canal overhead lattice ' + name, sourcePrototypes=[pid],
                           referencePrototype=pid, referenceRsi=RSI, referenceState=state,
                           placement='floor', sourceDirections=1, sourceSpriteRotates=True, useEntityRotation=True,
                           sourceSpriteOffset='0, 0.5' if name.startswith('Horizontal') else '0.25, 0.5',
                           description='Raised steel flanges and shallow cable runs. Inferred height matches the existing overhead lattice.',
                           parts=parts, spriteStates={state: dict(frames=[dict(parts=deepcopy(parts))], delays=[1])}))
    for name, entries in [('cmu_canal_cable_trays', models), ('cmu_canal_cable_trays_art', art)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(entries, sort_keys=False, width=100).encode())
    return models, art


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    build(project, project)
