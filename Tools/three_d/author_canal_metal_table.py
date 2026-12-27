"""Generate the two-tile Canal table using the tabletop, apron and leg pixels."""
from pathlib import Path
import json
import yaml
from PIL import Image
from surfaces import png_bytes

# CMU14 - the 64px source uses a half-tile northeast sprite offset.
RSI = '_RMC14/Structures/Furniture/Tables/tables_64x64.rsi'
SOURCE = 'RMCTableLargeMetalTable'
STATE = 'blackmetaltable'


def build(root, output):
    source = root / 'Resources/Textures' / RSI
    if {'name': STATE} not in json.loads((source / 'meta.json').read_bytes())['states']:
        raise ValueError('Recheck the static table state')
    image = Image.open(source / (STATE + '.png')).convert('RGBA')
    if image.size != (64, 64):
        raise ValueError(image.size)
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    folder = resources / 'Textures/CMU14/ThreeD/CanalTable'
    world.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    textures, parts, used = [], [], set()

    def crop(rect):
        x, y, r, b = rect
        strip = image.crop(rect)
        cells = {(u, v) for u in range(x, r) for v in range(y, b)}
        if not cells or cells & used or strip.getchannel('A').getextrema() != (255, 255):
            raise ValueError(rect)
        used.update(cells)
        index = 54560 + len(textures)
        sid = 'CMU3DCanalTableSteel' + str(index)
        path = folder / (sid + '.png')
        path.write_bytes(png_bytes(strip))
        textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=index,
                             texture='/' + path.relative_to(resources).as_posix()))
        return sid

    def part(label, rect, axis, start, end, bottom, top):
        x, _, r, _ = rect
        parts.append(dict(label=label, color='#FFFFFF', surface=crop(rect), surfaceAxis=axis,
                          min=f'{x/32-.5}, {start}, {bottom}', max=f'{r/32-.5}, {end}, {top}'))

    part('Worktop', (1, 33, 63, 51), 'XY', -.40625, .46875, .807, .86)
    part('Rear trim', (2, 32, 62, 33), 'XY', .46875, .5, .807, .86)
    part('Steel apron', (1, 51, 63, 55), 'XZ', -.39, .405, .67, .807)
    for name, l, r, x in [('Left', 1, 5, 1), ('Right', 59, 63, 60)]:
        part(name + ' bracket', (l, 55, r, 56), 'XZ', -.39, .405, .625, .67)
        part(name + ' front leg', (x, 56, x+3, 63), 'XZ', -.39, -.29625, 0, .625)
        back = dict(parts[-1], label=name + ' rear leg',
                    min=f'{x/32-.5}, .31125, 0', max=f'{(x+3)/32-.5}, .405, .625')
        parts.append(back)
    if len(used) != image.getchannel('A').histogram()[255]:
        raise ValueError('Recheck the table silhouette')
    model = dict(type='cmu3DModel', id='CMU3DCanalMetalTable', label='Canal two-tile steel table',
                 status='draft', sourcePrototypes=[SOURCE], referencePrototype=SOURCE,
                 referenceRsi=RSI, referenceState=STATE, sourceDirections=1, placement='floor',
                 useEntityRotation=True, supportSurface='Worktop', parts=parts,
                 description='Two-tile steel worktop. The height matches adjacent tables. Hidden structure is inferred.')
    for name, data in [('cmu_canal_metal_table', [model]), ('cmu_canal_metal_table_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=100).encode())
    return model, textures


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    build(project, project)
