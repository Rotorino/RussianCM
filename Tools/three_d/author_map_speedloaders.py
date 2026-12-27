"""Generate six reliefs per speedloader from the visible CM14 ground sprite layers."""
import copy
import json
from pathlib import Path

import yaml
from PIL import Image

# CMU14 - the five overlays represent the visualizer steps.
SOURCES = {
    'RMCSpeedLoader357Hollowpoint': ('357', 'spearhead', 14),
    'RMCSpeedLoaderM44': ('M44', 'm44', 15),
}
STATES = ('base', 'base-1', 'base-2', 'base-3', 'base-4', 'base-5')


def relief(x, y, rim):
    offset = abs(x - 16)
    if y < rim:
        if y == rim - 3:
            return 'recessed band', .051
        return 'exposed load', .077 if offset <= 5 else .068
    if y == rim or y == rim * 2 - 9:
        return 'carrier lip', .080 if offset <= 5 else .063
    if y > rim * 2 - 9:
        return 'handle', .072 if offset < 2 else .052
    return 'carrier', (.086 if offset <= 5 else .050)


def parts(image, rim):
    if image.size != (32, 32):
        raise ValueError('Unexpected source dimensions')
    cells = {}
    for y in range(32):
        for x in range(32):
            r, g, b, a = image.getpixel((x, y))
            if not a:
                continue
            if a != 255:
                raise ValueError('Recheck transparency')
            label, height = relief(x, y, rim)
            cells[x, y] = (label, height, f'#{r:02X}{g:02X}{b:02X}')
    output = []
    while cells:
        x, y = next(iter(cells))
        value = cells[x, y]
        end = x + 1
        while cells.get((end, y)) == value:
            end += 1
        bottom = y + 1
        while all(cells.get((i, bottom)) == value for i in range(x, end)):
            bottom += 1
        for j in range(y, bottom):
            for i in range(x, end):
                del cells[i, j]
        label, height, color = value
        output.append(dict(label=label, color=color, min=f'{(x-16)/32}, {(16-bottom)/32}, 0',
                           max=f'{(end-16)/32}, {(16-y)/32}, {height}'))
    return output


def build(root, output):
    models = []
    for prototype, (suffix, source, rim) in SOURCES.items():
        rsi = f'_RMC14/Objects/Weapons/Guns/Ammunition/SpeedLoaders/{source}.rsi'
        folder = root / 'Resources/Textures' / rsi
        meta = json.loads((folder / 'meta.json').read_bytes())
        if any({'name': state} not in meta['states'] for state in STATES):
            raise ValueError(rsi)
        states = {}
        for state in STATES:
            image = Image.open(folder / 'base.png').convert('RGBA')
            if state != 'base':
                image.alpha_composite(Image.open(folder / (state + '.png')).convert('RGBA'))
            states[state] = dict(frames=[dict(parts=parts(image, rim))], delays=[1])
        models.append(dict(type='cmu3DModel', id='CMU3DMapMagazineSpeedloader' + suffix,
                           label=suffix + ' speedloader', status='draft', sourcePrototypes=[prototype],
                           referencePrototype=prototype, referenceRsi=rsi, referenceState='base-5',
                           sourceDirections=1, placement='surface', sourceSpriteOffset='0, 0',
                           sourceSpriteRotates=True, useEntityRotation=True,
                           description='Six visual states from the ground sprite. Carrier curvature and depth are inferred.',
                           parts=copy.deepcopy(states['base-5']['frames'][0]['parts']), spriteStates=states))
    file = output / 'Content.CMU/Resources/ThreeD/Prototypes/World/cmu_map_speedloaders.yml'
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(yaml.safe_dump(models, sort_keys=False, width=100).encode())
    return models


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    build(project, project)
