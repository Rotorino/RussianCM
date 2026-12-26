"""CMU14 - generate the loose HG 37-12 with its fixed stock and original sprite offset."""
import json
from pathlib import Path

from PIL import Image
import yaml
from surfaces import png_bytes
from inventory import component_map, load_yaml


PROTOTYPE = 'RMCWeaponShotgunHG3712'
MODEL = 'CMU3DMapShotgunHG3712'
RSI = '_RMC14/Objects/Weapons/Guns/Shotguns/hg3712.rsi'
STOCK = '_RMC14/Objects/Weapons/Guns/Attachments/stock.rsi'
STOCK_ID = 'RMCAttachmentHG3712Stock'
SLOT = 'rmc-aslot-stock'


def build(project, output):
    source = project / 'Resources/Prototypes/_RMC14/Entities/Objects/Weapons/Guns'
    gun = next(e for e in yaml.safe_load((source / 'Shotguns/hg3712.yml').read_bytes())
               if e['id'] == PROTOTYPE)
    data = {e['type']: e for e in gun['components']}
    slots = data['AttachableHolder']['slots']
    if (not slots[SLOT]['locked'] or slots[SLOT]['startingAttachable'] != STOCK_ID or
            any('random' in s or (k != SLOT and 'startingAttachable' in s) for k, s in slots.items()) or
            data['Sprite']['sprite'] != RSI or data['Sprite']['layers'] != [
                dict(state='icon', map=['enum.GunVisualLayers.Base'])]):
        raise ValueError('Recheck the HG 37-12 ground appearance')
    definitions = load_yaml((source / 'Attachments/stock_attachments.yml').read_text('utf8'))
    stocks = {e['id']: e for e in definitions if e['type'] == 'entity'}
    attachment = stocks[STOCK_ID]
    components = component_map(attachment)
    if (attachment['parent'] != 'RMCStockAttachmentBase' or
            component_map(stocks['RMCStockAttachmentBase'])['Sprite']['sprite'] != STOCK or
            components['Sprite'] != dict(type='Sprite', state='hg3712_stock') or
            components['AttachableVisuals'] != dict(type='AttachableVisuals', suffix='')):
        raise ValueError('Recheck the locked attachment')
    offset = tuple(map(float, data['AttachableHolderVisuals']['offsets'][SLOT].split(',')))
    if offset != (-.52, -.029):
        raise ValueError('Stock alignment changed')
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/HG3712'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    parts, textures = [], []

    def layer(rsi, state, origin, layout):
        folder = project / 'Resources/Textures' / rsi
        meta = json.loads((folder / 'meta.json').read_bytes())
        image = Image.open(folder / (state + '.png')).convert('RGBA')
        if image.size != (32, 32) or dict(name=state) not in meta['states']:
            raise ValueError('Review ground image and frame count')
        pixels = {(x, y) for x in range(32) for y in range(32) if image.getpixel((x, y))[3]}
        dx, dy = origin
        for label, x, y, end, bottom, low, high in layout:
            cells = {(i, j) for i in range(x, end) for j in range(y, bottom)}
            crop = image.crop((x, y, end, bottom))
            if not cells <= pixels or crop.getchannel('A').getextrema() != (255, 255):
                raise ValueError(label)
            pixels -= cells
            a, b = round(dx + x/32 - .5, 7), round(dy + .5 - bottom/32, 7)
            c, d = round(dx + end/32 - .5, 7), round(dy + .5 - y/32, 7)
            part = dict(label=label, min=f'{a}, {b}, {low}', max=f'{c}, {d}, {high}')
            if len(crop.getcolors()) == 1:
                part['color'] = '#%02X%02X%02X' % crop.getpixel((0, 0))[:3]
            else:
                index = 54567 + len(textures)
                sid = 'CMU3DHG3712Detail' + str(index)
                path = art / (sid + '.png')
                path.write_bytes(png_bytes(crop))
                textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=index,
                                     texture='/' + path.relative_to(resources).as_posix()))
                part.update(color='#FFFFFF', surface=sid, surfaceAxis='XY')
            parts.append(part)
        if pixels:
            raise ValueError('Unassigned source pixels')

    # Coordinates follow the two independent source images. Preserve the small openings.
    layer(RSI, 'icon', (0, 0), [
        ('Rear notch', 5, 10, 7, 11, .037, .068),
        ('Rear ridge', 4, 11, 9, 12, .028, .078),
        ('Housing', 3, 12, 11, 17, .008, .096),
        ('Ribbed cover', 11, 12, 21, 16, 0, .104),
        ('Upper stripe', 21, 12, 27, 13, .033, .075),
        ('Front hood', 27, 12, 30, 13, .027, .078),
        ('Hood rear', 27, 11, 28, 12, .038, .067),
        ('Hood crest', 27, 10, 29, 11, .038, .067),
        ('Hood front', 29, 11, 30, 12, .038, .067),
        ('Front casing', 21, 13, 31, 15, .016, .088),
        ('Lower stripe', 21, 15, 32, 17, .022, .082),
        ('End cap', 27, 17, 29, 18, .033, .071),
        ('Foregrip', 11, 16, 21, 18, 0, .106),
        ('Foregrip rim', 12, 18, 20, 19, .013, .093),
        ('Grip top', 3, 17, 7, 18, .011, .093),
        ('Guard front', 8, 17, 9, 18, .04, .064),
        ('Guard base', 6, 18, 9, 19, .04, .064),
        ('Grip bend', 2, 18, 6, 19, .008, .096),
        ('Grip ridge', 1, 19, 6, 20, .004, .100),
        ('Grip', 0, 20, 5, 22, 0, .104),
        ('Grip band', 0, 22, 4, 23, .006, .098),
        ('Grip end', 1, 23, 4, 24, .014, .09),
    ])
    layer(STOCK, 'hg3712_stock', offset, [
        ('Fixed stock heel', 11, 12, 13, 17, .002, .106),
        ('Stock inset', 13, 12, 19, 17, .01, .098),
        ('Stock joint', 19, 12, 20, 17, 0, .11),
        ('Stock lip', 12, 17, 15, 18, .012, .096),
        ('Stock toe', 12, 18, 14, 19, .02, .088),
    ])
    model = dict(type='cmu3DModel', id=MODEL, label='HG 37-12 ground prop', status='draft',
                 sourcePrototypes=[PROTOTYPE], referencePrototype=PROTOTYPE, referenceRsi=RSI,
                 referenceState='icon', sourceDirections=1, placement='surface', useEntityRotation=True, parts=parts,
                 description='Loose ground appearance including the locked starting stock. '
                             'Depth and concealed faces are inferred. Additional attachments and held poses are separate.')
    for stem, entries in [('cmu_map_hg3712', [model]), ('cmu_map_hg3712_art', textures)]:
        (world / (stem + '.yml')).write_bytes(yaml.safe_dump(entries, sort_keys=False, width=100).encode())
    return model, textures


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    build(root, root)
