"""Author two-state map magazine reliefs from the declared CM14 sprite layers."""
import copy
import json
from pathlib import Path

import yaml
from PIL import Image

# CMU14 - exact owner, RSI, empty layer, indicator, and shape family.
SOURCES = {
    'AU14MagazinePistolM48A4': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m1984.rsi', 'base', 'mag-1', 'compact'),
    'AU14MagazineRifleL90': ('CMU14/Weapons/Guns/Ammo/Magazines/L90.rsi', 'base', 'mag-1', 'straight'),
    'AU14MagazineRifleL90M': ('CMU14/Weapons/Guns/Ammo/Magazines/L90M.rsi', 'base', 'mag-1', 'straight'),
    'AU14MagazineRifleM20A': ('CMU14/Weapons/Guns/Ammo/Magazines/m20amag.rsi', 'base', 'mag-1', 'curved'),
    'CMMagazinePistolM1984': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m1984.rsi', 'base', 'mag-1', 'compact'),
    'CMMagazinePistolM77AP': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m77.rsi', 'base_ap', 'base_ap-1', 'compact'),
    'CMMagazinePistolM88Rubber': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m77riot.rsi', 'base_ap', 'base_ap-1', 'compact'),
    'CMMagazinePistolMK80': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/mk80.rsi', 'base', 'mag-1', 'compact'),
    'CMMagazineRifleM4SPR': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m4spr.rsi', 'base', 'mag-1', 'curved'),
    'CMMagazineRifleM54C': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m54c.rsi', 'base', 'mag-1', 'straight'),
    'CMMagazineRifleM54CE2': ('CMU14/Objects/Weapons/Guns/Ammunition/Magazines/m41ae2/desert.rsi', 'base', 'mag-1', 'drum'),
    'CMMagazineRifleM54CExt': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m54ce.rsi', 'base', 'mag-1', 'straight'),
    'CMMagazineRifleM54CMK1': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m54cmk1.rsi', 'base', 'mag-1', 'straight'),
    'CMMagazineSMGM63': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m63.rsi', 'base', 'mag-1', 'straight'),
    'CMMagazineSMGM63Ext': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m63e.rsi', 'base', 'mag-1', 'straight'),
    'CMMagazineSniperM96S': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m42c.rsi', 'mag-0', 'mag-1', 'straight'),
    'CMU14MagazineRifleM54CRubber': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m54ceriot.rsi', 'base', 'mag-1', 'straight'),
    'CMUMagazinePistolM92X': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/b92fs.rsi', 'base', 'mag-1', 'compact'),
    'CMUMagazineRifleWEK17': ('CMU14/Weapons/Seegson/w_ek_17_magazine.rsi', 'base', 'mag-1', 'drum'),
    'RMCMagazineMar50LMG': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/mar50.rsi', 'base', 'mag-1', 'drum'),
    'RMCMagazinePistolD18': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m4a3.rsi', 'base', 'mag-1', 'compact'),
    'RMCMagazinePistolHandcannon': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/handcannon.rsi', 'base', 'mag-1', 'compact'),
    'RMCMagazinePistolL54': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/l54.rsi', 'base', 'mag-1', 'compact'),
    'RMCMagazinePistolM1984Rubber': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/m1984riot.rsi', 'base', 'mag-1', 'compact'),
    'RMCMagazinePistolMK45': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/mk45.rsi', 'base', 'mag-1', 'compact'),
    'RMCMagazinePistolT73': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/t73.rsi', 'base', 'mag-1', 'compact'),
    'RMCMagazinePistolT74Impact': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/t73.rsi', 'base', 'impact-1', 'compact'),
    'RMCMagazineRifleAR10': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/ar10.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineRifleL42A': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/l42a.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineRifleMAR40': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/mar40.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineRifleMAR40Ext': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/mar40e.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineRifleSSG45': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/ssg45.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineRifleSSG45Extended': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/ssg45e.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineRifleType71': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/type71.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineSMGFP9000': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/fp9000.rsi', 'base', 'mag-1', 'straight'),
    'RMCMagazineSMGMAC15Ext': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/mac15e.rsi', 'base', 'mag-1', 'straight'),
    'RMCMagazineSMGMP27': ('CMU14/Weapons/Magazines/mp27_old.rsi', 'base', 'mag-1', 'curved'),
    'RMCMagazineSMGType19': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/type19.rsi', 'base', 'mag-1', 'straight'),
    'RMCMagazineSMGType64': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/type64.rsi', 'base', 'mag-1', 'horizontal'),
    'RMCMagazineSMGUZIExt': ('_RMC14/Objects/Weapons/Guns/Ammunition/Magazines/uziextended.rsi', 'base', 'mag-1', 'straight'),
}


def relief(kind, x, y, image, shell, bounds, rows):
    left, top, right, bottom = bounds
    lo, hi = rows[y]
    color = image.getpixel((x, y))
    u, v = x - left, y - top
    width, height = right - left, bottom - top
    if color != shell.getpixel((x, y)):
        return 'load indicator', .078 if kind == 'drum' else .062
    if kind == 'drum':
        light = sum(color[:3])
        if light < 115:
            return 'rim shadow', .076
        if light < 170:
            return 'recessed face', .087
        if light < 235:
            return 'rolled rim', .104
        return 'raised detail', .115
    if kind == 'horizontal':
        if u < 5 or u >= width - 5:
            return 'end cap', .081
        if v < 2 or v >= height - 2:
            return 'rolled edge', .069
        return ('pressed rib', .082) if (u + 1) % 3 == 0 else ('panel', .072)
    scale = .83 if kind == 'compact' else 1
    if v >= height - 2:
        return 'shoe', round(scale * .09, 4)
    if v <= 1:
        return 'lip', round(scale * .082, 4)
    if x == lo or x == hi:
        return 'bevel', round(scale * .064, 4)
    if v == height - 3:
        return 'collar', round(scale * .071, 4)
    if kind == 'curved':
        return ('flute', .066) if sum(color[:3]) < 155 else ('rib', .081)
    return ('stamped channel', round(scale * .067, 4)) if x - lo in (2, 4) else ('face', round(scale * .078, 4))


def parts(kind, image, shell):
    lo, top, hi, bottom = bounds = image.getbbox()
    rows = {}
    for y in range(top, bottom):
        row = image.crop((lo, y, hi, y + 1)).getbbox()
        if row:
            rows[y] = lo + row[0], lo + row[2] - 1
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
            cells[x, y] = (*relief(kind, x, y, image, shell, bounds, rows), f'#{r:02X}{g:02X}{b:02X}')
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
    for prototype, (rsi, body, indicator, kind) in SOURCES.items():
        folder = next(root / base / 'Textures' / rsi for base in ('Content.CMU/Resources', 'Resources')
                      if (root / base / 'Textures' / rsi).is_dir())
        meta = json.loads((folder / 'meta.json').read_bytes())
        if any({'name': name} not in meta['states'] for name in (body, indicator)):
            raise ValueError(rsi)
        shell = Image.open(folder / (body + '.png')).convert('RGBA')
        filled = Image.alpha_composite(shell, Image.open(folder / (indicator + '.png')).convert('RGBA'))
        states = {}
        for state, image in ((body, shell), (indicator, filled)):
            boxes = parts(kind, image, shell)
            states[state] = dict(frames=[dict(parts=boxes)], delays=[1])
        suffix = prototype.split('Magazine', 1)[1]
        models.append(dict(type='cmu3DModel', id='CMU3DMapMagazine'+suffix, label=prototype,
                           status='draft', sourcePrototypes=[prototype], referencePrototype=prototype,
                           referenceRsi=rsi, referenceState=indicator, sourceDirections=1,
                           placement='surface', sourceSpriteOffset='0, 0', sourceSpriteRotates=True, useEntityRotation=True,
                           description='Relief based on the two composited source states. Depth is inferred.',
                           parts=copy.deepcopy(states[indicator]['frames'][0]['parts']), spriteStates=states))
    file = output / 'Content.CMU/Resources/ThreeD/Prototypes/World/cmu_map_magazine_variants.yml'
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(yaml.safe_dump(models, sort_keys=False, width=100).encode())
    return models


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    build(project, project)
