"""Generate the map magazine shells and their filled and empty reliefs from CM14 art."""
from pathlib import Path
import copy
import json
import yaml
from PIL import Image

SOURCES = {
    'RMCMagazineSMGNailgun': ('Nail', 'Nail strip', 'CMU14/Weapons/Magazines/nailgun_old.rsi'),
    'RMCMagazineRifleM16': ('M16', 'M16', '_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m16.rsi'),
    'RMCMagazineSMGPDW90': ('PDW90', 'PDW90', '_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/pdw90.rsi'),
}


def relief(kind, x, y, full):
    if kind == 'Nail':
        if y == 8:
            return ('exposed fastener', .0625) if full and x < 16 else ('feed lip', .083)
        if y in (9, 25):
            return 'end plate', .084
        if x in (13, 17):
            return 'folded rail', .072
        if y in (10, 24):
            return 'cross member', .076
        if x == 15:
            return ('spine', .067) if full else ('empty guide', .042)
        if full:
            return 'fastener column', .083 if y % 2 else .078
        return 'recessed channel', .049
    if kind == 'M16':
        if y == 10 and x > 15:
            return ('brass', .066) if full else ('follower', .035)
        if y < 12:
            return 'feed lip', .083
        if y >= 21 or y == 20 and x > 14:
            return 'angled shoe', .09
        if x in (11, 19):
            return 'outer flange', .07
        if x in (13, 15, 17) and (y >= 13 or x == 13):
            return 'stamped flute', .058
        return 'pressed shell', .078
    if x >= 24:
        return 'feed collar', .084
    if y in (14, 19):
        return 'rolled edge', .072
    if x in (5, 6, 9, 23) or y in (15, 18):
        return 'frame', .082
    if full:
        return 'load window', .074 if x % 2 else .067
    return 'empty window', .045


def compose(folder, state):
    image = Image.open(folder / 'base.png').convert('RGBA')
    if state == 'mag-1':
        image.alpha_composite(Image.open(folder / 'mag-1.png').convert('RGBA'))
    return image


def parts(kind, image, full):
    cells = {}
    if image.size != (32, 32):
        raise ValueError('Only the original single-frame art is supported')
    for y in range(32):
        for x in range(32):
            r, g, b, a = image.getpixel((x, y))
            if not a:
                continue
            if a != 255:
                raise ValueError('Translucent art requires a separate material')
            cells[x, y] = (*relief(kind, x, y, full), f'#{r:02X}{g:02X}{b:02X}')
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
        label, z, color = value
        output.append(dict(label=label, color=color,
                           min=f'{(x-16)/32}, {(16-bottom)/32}, 0',
                           max=f'{(end-16)/32}, {(16-y)/32}, {z}'))
    return output


def build(root, output):
    models = []
    for prototype, (kind, label, rsi) in SOURCES.items():
        folder = next(root / base / 'Textures' / rsi for base in ('Content.CMU/Resources', 'Resources')
                      if (root / base / 'Textures' / rsi).is_dir())
        meta = json.loads((folder / 'meta.json').read_bytes())
        if meta['states'] != [{'name': 'base'}, {'name': 'mag-1'}]:
            raise ValueError(rsi)
        states = {}
        for state in ('base', 'mag-1'):
            boxes = parts(kind, compose(folder, state), state == 'mag-1')
            states[state] = dict(frames=[dict(parts=boxes)], delays=[1])
        models.append(dict(type='cmu3DModel', id='CMU3DMapMagazine'+kind, label=label+' magazine',
                           status='draft', sourcePrototypes=[prototype], referencePrototype=prototype,
                           referenceRsi=rsi, referenceState='mag-1', sourceDirections=1,
                           placement='surface', sourceSpriteOffset='0, 0', sourceSpriteRotates=True, useEntityRotation=True,
                           description='Two source compositions with raised edges and recessed guides. Depth is inferred.',
                           parts=copy.deepcopy(states['mag-1']['frames'][0]['parts']), spriteStates=states))
    file = output / 'Content.CMU/Resources/ThreeD/Prototypes/World/cmu_map_magazines.yml'
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(yaml.safe_dump(models, sort_keys=False, width=100).encode())
    return models


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    build(project, project)
