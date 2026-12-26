"""Build source-coloured connected glazing without consuming texture atlas slots."""
from pathlib import Path
import json

from PIL import Image
import yaml

import build_models as bm
from inventory import Resolver, component_map, load_prototypes
from layout import connected_parts

ROOT = bm.ROOT
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_windows.yml'
NOTE = ROOT / 'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_WINDOWS.md'
# Top of the sill and jamb width measured in the 32px reference sprite.
# The third value is the inferred glass opacity, in the renderer's 0..255 range.
GROUPS = (
    ('Almayer reinforced', 22, 5, 98, ['CMWindowReinforcedAlmayer', 'CMWindowReinforcedAlmayerHull']),
    ('Tinted white', 23, 5, 230, ['AU14WindowTintedWhite']),
    ('Corsat reinforced', 22, 5, 120, ['RMCWindowCorsatReinforced', 'RMCWindowCorsatHull']),
    ('Solaris reinforced', 22, 5, 112, ['CMWindowSolarisReinforced', 'CMWindowSolarisHull']),
    ('White colony', 22, 5, 95, ['CMWindowWhiteColony']),
    ('Solaris', 22, 5, 95, ['CMWindowSolaris']),
    ('Hybrisa office', 22, 5, 100, ['RMCWindowHybrisaOfficeReinforced']),
    ('Hangar', 22, 5, 145, ['RMCWindowHangar']),
    ('Hybrisa research', 22, 5, 105, ['RMCWindowHybrisaResearchReinforced']),
    ('Shiva prefab', 22, 5, 105, ['CMWindowShiva']),
    ('Kutjevo reinforced', 22, 5, 125, ['RMCWindowKutjevoReinforced', 'RMCWindowKutjevoHull']),
    ('Corsat research', 22, 5, 135, ['RMCWindowCorsatReinforcedResearch', 'RMCWindowCorsatHullResearch']),
    ('Bunker', 22, 5, 150, ['RMCWindowBunker']),
    ('Reinforced white', 22, 5, 108, ['CMWindowReinforcedWhite', 'CMWindowReinforcedWhiteHull']),
    ('Corsat security', 22, 5, 145, ['RMCWindowCorsatReinforcedSecurity', 'RMCWindowCorsatHullSec']),
    ('Hybrisa', 22, 5, 95, ['RMCWindowHybrisa']),
    ('Kutjevo', 22, 5, 100, ['RMCWindowKutjevo']),
    ('Chigusa', 22, 5, 140, ['RMCWindowChigusa']),
    ('Spaceport reinforced', 22, 4, 110, ['RMCWindowHybrisaSpacePortReinforced']),
    ('Reinforced timber', 22, 4, 128, ['RMCWindowWoodReinforced']),
    ('Timber', 22, 4, 100, ['RMCWindowWood']),
    ('White colony hull', 22, 5, 108, ['CMWindowWhiteColonyHull']),
    ('AI reinforced', 22, 5, 128, ['RMCWindowAIReinforced']),
    ('AI reinforced hull', 22, 5, 128, ['RMCWindowReinforcedAIHull']),
    ('Prison', 22, 5, 120, ['RMCWindowPrison']),
    ('Spaceport', 22, 4, 100, ['RMCWindowHybrisaSpacePort']),
    ('Spaceport cell', 22, 4, 120, ['RMCWindowHybrisaSpacePortCell']),
    ('Hunter reinforced', 22, 5, 128, ['RMCHunterReinforcedWindow']),
)


def color_blocks(image):
    """Coalesce identical runs vertically without changing the sampled grid."""
    active = {}
    for y in range(image.height + 1):
        runs = {}
        x = 0
        while y < image.height and x < image.width:
            color = image.getpixel((x, y))
            right = x + 1
            while right < image.width and image.getpixel((right, y)) == color:
                right += 1
            if color[3]:
                key = (x, right, color)
                runs[key] = active.pop(key, y)
            x = right
        for (left, right, color), top in active.items():
            yield left, top, right, y, color
        active = runs


def layer(name, image, columns, rows, left, right, bottom, top, depth, opacity=255, omit=0):
    parts = []
    grid = image.resize((columns, rows), Image.Resampling.NEAREST)
    for x0, y0, x1, y1, color in color_blocks(grid):
        x = lambda u: left + (right - left) * u / columns
        z = lambda v: top - (top - bottom) * v / rows
        rgba = (*color[:3], round(color[3] * opacity / 255))
        part = dict(label=f'{name} {x0}.{y0}', min=f'{x(x0):.6f}, {-depth:g}, {z(y1):.6f}',
                    max=f'{x(x1):.6f}, {depth:g}, {z(y0):.6f}', color='#%02X%02X%02X%02X' % rgba)
        if omit:
            part['omitWhenConnected'] = omit
        parts.append(part)
    return parts


def assembly(label, sill, jamb, opacity, refs, components):
    sprite, smooth = components[0]['Sprite'], components[0]['IconSmooth']
    rsi, base = sprite['sprite'], smooth['base']
    assert smooth['mode'] == 'CardinalFlags' and smooth['key'] in ('windows', 'walls')
    for c in components:
        assert c['Sprite']['sprite'] == rsi and c['IconSmooth'] == smooth
        assert set(c['Sprite']) <= {'type', 'sprite', 'state', 'drawdepth','color'}
        assert c['Sprite'].get('color') == sprite.get('color')
    folder = bm.resource_file(rsi)
    meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
    states = {s['name']: s for s in meta['states']}
    for mask in range(16):
        state = base + str(mask)
        assert states[state].get('directions', 1) == 1 and 'delays' not in states[state]
        with Image.open(folder / (state + '.png')) as im:
            assert im.size == (32, 32)
    isolated = Image.open(folder / (base + '0.png')).convert('RGBA')
    joined = Image.open(folder / (base + '12.png')).convert('RGBA')
    # Elevations retain sampled source colors and sill/pane proportions. The
    # free-end carriers are deeper than the continuous glass and withdraw on joins.
    rail_z = 2.6 * (32 - sill) / 32
    parts = layer('sill', joined.crop((0, sill, 32, 32)), 16, 5, -.5, .5, 0, rail_z, .13)
    parts += layer('glazing', joined.crop((0, 0, 32, sill)), 16, 8, -.5, .5, rail_z, 2.6, .028, opacity)
    for name, x, flag in [('west jamb', 0, 8), ('east jamb', 32 - jamb, 4)]:
        parts += layer(name, isolated.crop((x, 0, x + jamb, sill)), 2, 8, x / 32 - .5,
                       (x + jamb) / 32 - .5, rail_z, 2.6, .10, omit=flag)
    uid = 'CMU3DColonyGlazing' + (refs[0].split('Window', 1)[1] or refs[0].removeprefix('RMC').removesuffix('Window'))
    model = dict(type='cmu3DModel', id=uid, label=label + ' window', status='draft', sourcePrototypes=refs,
                 referencePrototype=refs[0], referenceRsi=rsi, referenceState=base + '0',
                 connectToNeighbours=True, description='Source-coloured solid sill, thin pane and free-end carriers. '
                 'Connected panel geometry follows cardinal neighbours. Heights, thickness and glazing opacity '
                 'are inferred. See SOURCES_COLONY_WINDOWS.md.', parts=parts)
    if tint := sprite.get('color'):
        model.update(bakedSpriteTint=tint,referenceTint=tint)
        factors=bytes.fromhex(tint.lstrip('#'))
        for part in parts:
            color=bytes.fromhex(part['color'][1:])
            part['color']='#'+bytes([round(v*k/255) for v,k in zip(color[:3],factors)]+[color[3]]).hex().upper()
    checked = bm.validate_model(model)
    for mask in range(16):
        pose = connected_parts(checked['parts'], mask)
        assert pose and all(a < b for part in pose for a, b in zip(part['min'], part['max']))
        assert all(-.500001 <= v <= .500001 for p in pose for v in (*p['min'][:2], *p['max'][:2]))
        assert all(not (p.get('omitWhenConnected') and mask == 15) for p in pose)
    return model, meta, base


def main():
    kinds, _, _ = load_prototypes(ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    models, credits = [], []
    rows = ['| Assembly | Source RSI | State prefix | Exact prototypes |', '| --- | --- | --- | --- |']
    for label, sill, jamb, opacity, refs in GROUPS:
        model, meta, base = assembly(label, sill, jamb, opacity, refs,
                                     [component_map(resolver.resolve(ref)) for ref in refs])
        models.append(model)
        rows.append(f"| {label} | `{model['referenceRsi']}` | `{base}` | {', '.join(refs)} |")
        credit = f"{meta['license']}. {meta['copyright']}"
        if credit not in credits:
            credits.append(credit)
    OUTPUT.write_text(yaml.safe_dump(models, sort_keys=False, width=110), encoding='utf-8')
    library = bm.load_models(OUTPUT)
    for model in library:
        assert bm.glb_bytes(model)[:4] == b'glTF'
    NOTE.write_text('# Connected colony glazing\n\n' + '\n'.join(rows) +
                    '\n\nSills and pane faces use nearest-neighbour samples of the east–west connected sprites. '
                    'Free ends use the jambs of the isolated sprite. Cardinal connections clip, join and rotate '
                    'the assemblies. The elevation, thickness and glass opacity are inferred. All sixteen source '
                    'states are checked for each assembly. Junction geometry follows the existing connected panel '
                    'adapter.\n\n## Original credits\n\n' + '\n\n'.join(credits) + '\n', encoding='utf-8')
    print(f'{len(models)} glazing assemblies, {sum(len(m["sourcePrototypes"]) for m in models)} exact bindings, '
          f'{16 * len(models)} source states verified.')


if __name__ == '__main__':
    main()
