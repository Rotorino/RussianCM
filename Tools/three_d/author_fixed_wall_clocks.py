"""CMU14 - the two stationary clock faces in the Canal and Charon maps."""
import copy
import hashlib
from pathlib import Path

import yaml
from model_yaml import native_part_bounds
from PIL import Image

RSI = '_RMC14/Objects/Devices/clocks.rsi'
CLOCKS = {
    'RMCWoodClock': ('wood_clock', '324d0b1cacf5a687b750557cf7fdfc7e0b899835413e40fb5b96fa124c804d1f'),
    'RMCGoldClock': ('gold_clock', 'e827bdee6de7ad161b19ffc709850d84d522f382e7718a26c5ebcdec2ccbeca5'),
}


def relief(color, x, y):
    if color == '#000000':
        return 'Hands', .572
    if color == '#8B8B8B':
        return 'Index', .563
    if color in ('#DBD0B4', '#E5DDC8', '#D6C9A8'):
        return 'Dial', .558
    if y == 17 or (y < 21 and (x-15)**2 + (y-22)**2 > 25):
        return 'Case shadow', .538
    return 'Bezel', .579


def author(project, dest):
    models = []
    for owner, (state, digest) in CLOCKS.items():
        file = project / 'Resources/Textures' / RSI / (state + '.png')
        if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError(file)
        with Image.open(file) as original:
            image = original.convert('RGBA')
        pixels = {}
        for x in range(32):
            for y in range(32):
                r, g, b, alpha = image.getpixel((x, y))
                if alpha == 0:
                    continue
                if alpha != 255:
                    raise ValueError('Expected opaque dial artwork')
                color = f'#{r:02X}{g:02X}{b:02X}'
                pixels[x, y] = (*relief(color, x, y), color)
        parts = []
        while pixels:
            x, y = min(pixels, key=lambda p: (p[1], p[0]))
            style = pixels[x, y]
            label, front, color = style
            right, bottom = x + 1, y + 1
            while pixels.get((right, y)) == style:
                right += 1
            while all(pixels.get((i, bottom)) == style for i in range(x, right)):
                bottom += 1
            for i in range(x, right):
                for j in range(y, bottom):
                    del pixels[i, j]
            parts.append(dict(label=label, min=[(x-16)/32, -front, 1.8+(23-bottom)/32],
                              max=[(right-16)/32, -.478, 1.8+(23-y)/32], color=color))
        models.append(dict(type='cmu3DModel', id='CMU3DMap'+owner, status='draft',
                           label='Wooden wall clock' if state=='wood_clock' else 'Gold wall clock',
                           sourcePrototypes=[owner], referencePrototype=owner,
                           referenceRsi=RSI, referenceState=state, sourceDirections=1,
                           sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                           parts=parts, spriteStates={state: dict(frames=[dict(parts=copy.deepcopy(parts))], delays=[1])},
                           description='Static original face at 32 pixels per tile. Case thickness and 1.80 mounting height inferred.'))
    output = dest / 'Content.CMU/Resources/ThreeD/Prototypes/World/cmu_fixed_wall_clocks.yml'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(yaml.safe_dump(native_part_bounds(models), sort_keys=False, width=110).encode())
    return models


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    author(root, root)
