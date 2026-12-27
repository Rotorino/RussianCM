"""CMU14 tactical lantern. Preserve the two light poses on an upright housing."""
import copy
import json
from pathlib import Path

import yaml
from PIL import Image
from surfaces import png_bytes


MODEL = 'CMU3DMapTacticalLantern'
PROTOTYPE = 'CMUFlashlightLanternTactical'
RSI = 'CMU14/Objects/CM13/CMUFlashlightLanternTactical.rsi'
FIRST = 54677


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/TacticalLantern'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    folder = project / 'Content.CMU/Resources/Textures' / RSI
    data = json.loads((folder / 'meta.json').read_bytes())
    textures, seen = [], {}

    def surface(image):
        identity = image.size, image.tobytes()
        if identity not in seen:
            slot = FIRST + len(textures)
            sid = 'CMU3DTacticalLantern' + str(slot)
            path = art / (sid + '.png')
            path.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + path.relative_to(resources).as_posix()))
            seen[identity] = sid
        return seen[identity]

    poses = {}
    for state in ['lantern', 'lantern-on']:
        if dict(name=state) not in data['states']:
            raise ValueError(state)
        frame = Image.open(folder / 'lantern.png').convert('RGBA')
        if state == 'lantern-on':
            frame.alpha_composite(Image.open(folder / 'lantern-on.png').convert('RGBA'))
        if frame.size != (32, 32):
            raise ValueError('Review frame size')
        occupied = {(x, y) for x in range(32) for y in range(32) if frame.getpixel((x, y))[3]}
        parts = []

        def segment(label, rect, depth):
            x, y, r, b = rect
            pixels = {(i, j) for i in range(x, r) for j in range(y, b)}
            crop = frame.crop(rect)
            if not pixels <= occupied or crop.getchannel('A').getextrema() != (255, 255):
                raise ValueError(label)
            occupied.difference_update(pixels)
            parts.append(dict(label=label, color='#FFFFFF', surfaceAxis='XZ', surface=surface(crop),
                              min=f'{x/32-.5}, {-depth}, {(27-b)/32}',
                              max=f'{r/32-.5}, {depth}, {(27-y)/32}'))

        segment('Raised cap', (11, 8, 22, 10), .11)
        segment('Left shoulder', (11, 10, 13, 14), .095)
        segment('Switch plate', (13, 10, 20, 14), .122)
        segment('Right shoulder', (20, 10, 22, 14), .095)
        segment('Upper band', (11, 14, 22, 16), .13)
        segment('Left guard', (11, 16, 13, 24), .111)
        segment('Right guard', (20, 16, 22, 24), .111)
        for y in range(16, 24):
            segment('Lens' if y % 2 == 0 else 'Grille', (13, y, 20, y+1), .114 if y % 2 == 0 else .129)
        segment('Lower band', (11, 24, 22, 26), .13)
        segment('Left foot', (12, 26, 15, 27), .103)
        segment('Right foot', (18, 26, 21, 27), .103)
        if occupied:
            raise ValueError('Unassigned ground pixels')
        poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
    model = dict(type='cmu3DModel', id=MODEL, label='Tactical lantern', status='draft',
                 sourcePrototypes=[PROTOTYPE], referencePrototype=PROTOTYPE, referenceRsi=RSI,
                 referenceState='lantern', sourceDirections=1, placement='surface', useEntityRotation=True,
                 sourceSpriteRotates=True, sourceSpriteOffset='0, 0',
                 description='Upright housing with a recessed lens and raised grille. '
                             'The original light layer controls the visible state. Depth is inferred.',
                 parts=copy.deepcopy(poses['lantern']['frames'][0]['parts']), spriteStates=poses)
    for name, entries in [('cmu_tactical_lantern', [model]), ('cmu_tactical_lantern_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(entries, sort_keys=False, width=105).encode())
    return model, textures


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    build(root, root)
