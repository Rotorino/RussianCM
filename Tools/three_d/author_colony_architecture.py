"""Build colony structural walls from the deployed CornerFill sprites."""
from pathlib import Path
import json

from PIL import Image
import yaml

import build_models as bm
from inventory import Resolver, component_map, load_prototypes
from layout import corner_parts

ROOT = bm.ROOT
RESOURCES = ROOT / 'Content.CMU/Resources'
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_walls.yml'
TEXTURES = RESOURCES / 'Textures/CMU14/ThreeD/ColonyArchitecture'
REFERENCE = TEXTURES / 'reference.rsi'
# Exact bindings. A shared group must resolve to the same CornerFill artwork.
GROUPS = (
    ('Plastitanium window', ['PlastitaniumWindowIndestructible']),
    ('Corsat wall', ['RMCWallCorsat']),
    ('Corsat reinforced wall', ['RMCWallCorsatReinforced', 'RMCWallCorsatHull']),
    ('Strata reinforced wall', ['RMCWallStrataReinforced', 'RMCWallStrataHull']),
    ('Solaris wall', ['CMWallSolaris']),
    ('Solaris reinforced wall', ['CMWallSolarisReinforced', 'CMWallSolarisHull']),
    ('Almayer dark hull', ['CMWallMetalAlmayer', 'CMWallReinforcedAlmayer', 'CMWallReinforcedHeavyAlmayer']),
    ('Almayer white hull', ['CMWallMetalAlmayerWhite', 'CMWallReinforcedAlmayerWhite', 'CMWallReinforcedHeavyAlmayerWhite']),
    ('Reinforced metal wall', ['CMWallReinforced', 'CMWallReinforcedHeavy']),
    ('Metal wall', ['CMWallMetal']),
    ('Wood wall', ['CMWallWood', 'AU14BuildWallWood', 'CMUWallWoodReinforcedHeavy']),
    ('Engineer ship wall', ['RMCWallEngineer']),
    ('Hybrisa ribbed hull', ['RMCWallHybrisaHull']),
    ('Hybrisa research wall', ['RMCWallHybrisaResearchReinforced', 'RMCWallHybrisaResearchHull']),
    ('Shiva reinforced prefab wall', ['RCMWallShivaReinforcedFab', 'RCMWallShivaInvincibleFab']),
    ('Shiva prefab wall', ['RCMWallShivaFab']),
    ('Concrete bunker wall', ['RMCWallBunker']),
    ('Kutjevo reinforced wall', ['RMCWallKutjevoReinforced', 'RMCWallKutjevoHull']),
    ('Hybrisa office wall', ['RMCWallHybrisaOffice']),
    ('Hunter ship hull', ['CMUHunterShipWallTurfClosedWallHuntershipHunterBase',
                          'CMUHunterShipWallTurfClosedWallHuntershipInnerhullHunterBase',
                          'CMUHunterShipWallTurfClosedWallHuntershipReinforcedHunterBase']),
    ('Runed temple sandstone', ['RMCWallSandstoneTempleRuned']),
    ('Spaceport reinforced wall', ['RMCWallHybrisaSpacePortReinforced', 'RMCWallHybrisaSpacePortHull']),
    ('Hangar wall', ['RMCWallHangar']),
    ('Chigusa wall', ['RMCWallChigusa']),
    ('Kutjevo wall', ['RMCWallKutjevo']),
    ('Orange Shiva prefab wall', ['RCMWallShivaReinforcedFabOrange']),
    ('Red Shiva prefab wall', ['RCMWallShivaReinforcedFabRed']),
    ('Blue Shiva prefab wall', ['RCMWallShivaReinforcedFabBlue']),
    ('Unlit AI hull', ['CMWallReinforcedHeavyAlmayerAINoLights']),
    ('Cult wall', ['CMWallCult']),
    ('Hybrisa engineering hull', ['RMCWallHybrisaEngiHull']),
    ('Temple sandstone', ['RMCWallSandstoneTemple', 'CMUYautjaPreserveSandstoneTemple']),
    ('Pink Shiva prefab wall', ['RCMWallShivaReinforcedFabPink']),
    ('Spaceport wall', ['RMCWallHybrisaSpacePort']),
    ('Hunter wall', ['RMCWallHunter']),
    ('Hybrisa research wall', ['RMCWallHybrisaResearch']),
    ('Degraded hunter wall', ['RMCWallHunterDegraded']),
    ('Hybrisa medical reinforced wall', ['RMCWallHybrisaMedicalReinforced', 'RMCWallHybrisaMedicalHull']),
    ('White Shiva prefab wall', ['RCMWallShivaReinforcedFabWhite']),
    ('Sandstone wall', ['RMCWallSandstone']),
    ('Uranium wall', ['RMCWallUranium']),
    ('Plastitanium wall', ['WallPlastitaniumIndestructible']),
    ('Solid steel wall', ['WallSolid']),
    ('Concrete wall', ['WallConcrete']),
    ('Wood plank wall', ['WallWood']),
    ('Shuttle hull wall', ['WallShuttle']),
    ('Reinforced station window', ['ReinforcedWindow']),
    ('Station window', ['Window']),
    ('Shuttle window', ['ShuttleWindow']),
    ('Reinforced plasma window', ['ReinforcedPlasmaWindow']),
    ('Reinforced station wall', ['WallReinforced']),
)
CORNERS = (('SE', 0), ('NE', 2), ('NW', 1), ('SW', 3))


def vector(coords):
    return ', '.join(f'{v:g}' for v in coords)


def box(label, low, high, color='#FFFFFF', **kwargs):
    return dict(label=label, min=vector(low), max=vector(high), color=color, **kwargs)


def compose(frames, states, rects):
    result = Image.new('RGBA', (32, 32))
    for state, (_, direction) in zip(states, CORNERS):
        result.alpha_composite(frames[state, direction], rects[direction][:2])
    return result


def make_model(label, prototypes, rsi, base, atlas, tint):
    folder = bm.resource_file(rsi)
    meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
    states = {s['name']: s for s in meta['states']}
    first = Image.open(folder / (base + '0.png')).convert('RGBA').crop((0, 0, 32, 32))
    split = first.getbbox()[1]
    assert split in (6, 16), (rsi, base, split)
    rects = ((16, split, 32, 32), (0, 0, 16, split), (16, 0, 32, split), (0, split, 16, 32))
    name = prototypes[0]
    uid = 'CMU3D' + name.removeprefix('RMCWall').removeprefix('CMWall').removeprefix('RCMWall') + 'StructuralWall'
    glazing = 'Window' in name
    surfaces, crops, frames = [], {}, {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in crops:
            art = f'{uid}Art{len(surfaces):02}'
            crops[key] = art
            image.save(TEXTURES / (art + '.png'))
            surfaces.append(dict(type='cmu3DSurface', id=art, atlasIndex=atlas(art),
                                 texture=f'/Textures/CMU14/ThreeD/ColonyArchitecture/{art}.png'))
        return crops[key]

    slots = []
    for state in range(8):
        frame_name = f'{base}{state}'
        state_meta = states[frame_name]
        assert state_meta['directions'] == 4
        delays = state_meta.get('delays', [[1]] * 4)
        sheet = Image.open(folder / (frame_name + '.png')).convert('RGBA')
        columns = sheet.width // 32
        offset = 0
        for direction, rect in enumerate(rects):
            count = len(delays[direction])
            frames_in_direction = []
            for index in range(offset, offset + count):
                x, y = (index % columns) * 32, (index // columns) * 32
                frames_in_direction.append(sheet.crop((x, y, x + 32, y + 32)))
            offset += count
            frame = frames_in_direction[0]
            assert all(other.tobytes() == frame.tobytes() for other in frames_in_direction), frame_name
            patch = frame.crop(rect)
            assert frame.getbbox() == rect
            if not glazing:
                assert patch.getchannel('A').getextrema() == (255, 255)
            frames[state, direction] = patch
            slots.append(surface(patch))

    compose(frames, [0] * 4, rects).save(REFERENCE / (name + '.png'))
    parts = []
    for corner, direction in CORNERS:
        l, t, r, b = rects[direction]
        parts.append(box(corner + ' connected crown', (l / 32 - .5, .5 - b / 32, 2.76),
                         (r / 32 - .5, .5 - t / 32, 2.8), surface=slots[direction], surfaceAxis='XY'))

    # E/W-joined source facade. Its sill, panel field and head occupy distinct depths.
    straight = compose(frames, [1, 4, 1, 4], rects)
    for course, rows, bottom, top, radius in (
        ('foot', (27, 32), 0, .24, .5),
        ('panel', (11, 27), .24, 2.30, .478),
        ('head', (6, 11), 2.30, 2.76, .5),
    ):
        strip = straight.crop((0, rows[0], 32, rows[1]))
        face = surface(strip)
        color = '#%02X%02X%02X' % max(strip.getcolors(), key=lambda entry: entry[0])[1][:3]
        inner = radius - .008
        if not glazing:
            parts.append(box(course + ' core', (-inner, -inner, bottom), (inner, inner, top), color))
        for side, lo, hi, axis in (
            ('south', (-radius, -radius), (radius, -inner), 'XZ'),
            ('north', (-radius, inner), (radius, radius), 'XZ'),
            ('east', (inner, -inner), (radius, inner), 'YZ'),
            ('west', (-radius, -inner), (-inner, inner), 'YZ'),
        ):
            parts.append(box(f'{side} {course}', (*lo, bottom), (*hi, top), surface=face, surfaceAxis=axis))

    model = dict(type='cmu3DModel', id=uid, status='draft', label=label,
                 sourcePrototypes=prototypes, referencePrototype=name,
                 referenceRsi='CMU14/ThreeD/ColonyArchitecture/reference.rsi', referenceState=name,
                 description='Solid wall with grid-connected original crown artwork and a recessed panel course. '
                             'Side height and depth are inferred. See SOURCES_COLONY_ARCHITECTURE.md.',
                 cornerSurfaces=slots, parts=parts)
    if glazing:
        model['description'] = ('Connected window crown with the original glazing alpha and four thin side faces. '
                                'Height and depth are inferred. See SOURCES_COLONY_ARCHITECTURE.md.')
    if tint.upper() != '#FFFFFF':
        channels = bytes.fromhex(tint.lstrip('#'))
        model.update(referenceTint=tint, bakedSpriteTint=tint)
        for part in parts:
            rgb = bytes.fromhex(part['color'].lstrip('#'))
            part['color'] = '#' + ''.join(f'{round(c * t / 255):02X}' for c, t in zip(rgb, channels))
    saved = {row['id']: Image.open(TEXTURES / (row['id'] + '.png')).convert('RGBA') for row in surfaces}
    for mask in range(256):
        n, s, e, w, ne, se, sw, nw = [bool(mask & bit) for bit in (1, 2, 4, 8, 16, 32, 64, 128)]
        expected = compose(frames, (e + 2*se + 4*s, n + 2*ne + 4*e, w + 2*nw + 4*n, s + 2*sw + 4*w), rects)
        actual = Image.new('RGBA', (32, 32))
        for part, (_, direction) in zip(corner_parts(model, mask), CORNERS):
            actual.alpha_composite(saved[part['surface']], rects[direction][:2])
        assert actual.tobytes() == expected.tobytes(), (name, mask)
    return model, surfaces, meta


def main():
    REFERENCE.mkdir(parents=True, exist_ok=True)
    entries, references, credits = [], [], []
    previous, occupied, slots_elsewhere, bound = {}, set(), set(), set()
    for path in sorted(bm.WORLD_SOURCE.glob('*.yml')):
        for entry in yaml.load(path.read_text(encoding='utf-8-sig'), Loader=yaml.CSafeLoader):
            if entry['type'] == 'cmu3DSurface':
                occupied.add(entry['atlasIndex'])
                if path == OUTPUT:
                    previous[entry['id']] = entry['atlasIndex']
                else:
                    slots_elsewhere.add(entry['atlasIndex'])
            if path != OUTPUT:
                bound.update(entry.get('sourcePrototypes', []))
    available = iter(i for i in range(7000,8000) if i not in occupied)

    def atlas(uid):
        return previous[uid] if uid in previous and previous[uid] not in slots_elsewhere else next(available)

    kinds, _, _ = load_prototypes(ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    source_rows = []
    for label, prototypes in GROUPS:
        assert not bound.intersection(prototypes), prototypes
        bound.update(prototypes)
        resolved = [component_map(resolver.resolve(proto)) for proto in prototypes]
        rsi = resolved[0]['Sprite']['sprite']
        smooth = resolved[0]['IconSmooth']
        tint = resolved[0]['Sprite'].get('color', '#FFFFFF')
        assert smooth.get('mode', 'Corners') == 'Corners' and smooth['key'] == 'walls'
        for components in resolved:
            sprite = components['Sprite']
            assert sprite['sprite'] == rsi and components['IconSmooth'] == smooth
            assert sprite.get('color', '#FFFFFF') == tint and not sprite.get('noRot', False)
            assert set(sprite) <= {'sprite', 'type', 'state', 'drawdepth', 'color', 'noRot'}, prototypes
        model, surfaces, meta = make_model(label, prototypes, rsi, smooth['base'], atlas, tint)
        source_rows.append(f"| {label} | `{rsi}` | `{smooth['base']}` | {', '.join(prototypes)} |")
        entries.extend([model, *surfaces])
        references.append(dict(name=prototypes[0]))
        assert meta['license'] == 'CC-BY-SA-3.0'
        if meta['copyright'] not in credits:
            credits.append(meta['copyright'])
    copyright_text = '\n'.join(credits) + '\nCMU 3D adaptations use original CornerFill crops and compositions.'
    (TEXTURES / 'LICENSE.txt').write_text('CC-BY-SA-3.0\n' + copyright_text + '\n', encoding='utf-8')
    (REFERENCE / 'meta.json').write_text(json.dumps(dict(version=1, license='CC-BY-SA-3.0',
        copyright=copyright_text, size=dict(x=32, y=32), states=references), indent=2) + '\n', encoding='utf-8')
    OUTPUT.write_text(yaml.safe_dump(entries, sort_keys=False, width=110), encoding='utf-8')
    note = RESOURCES / 'Models/CMU14/Garrison/SOURCES_COLONY_ARCHITECTURE.md'
    note.write_text('# Colony and ship structural walls\n\n'
                    'The assemblies bind the following world sprites and IconSmooth bases. Hull mapping icons '
                    'can differ from their in-world sprite.\n\n'
                    '| Assembly | World RSI | CornerFill prefix | Exact prototypes |\n'
                    '| --- | --- | --- | --- |\n' + '\n'.join(source_rows) +
                    '\n\nEach crown preserves the source corner composition. The isolated preview is assembled '
                    'from state zero. Sills, recessed panels and heads use bands of the east–west connected '
                    'sprite. Windows retain the original alpha and have hollow interiors. Height and depth '
                    'are inferred. Prototype tint is applied once.\n\n'
                    'Run `python Tools/three_d/author_colony_architecture.py` to reproduce the assets and '
                    'compare every neighbour mask against the source directional sheets. Each frame of an '
                    'animated sequence must have identical pixels to qualify as a static composition.\n\n'
                    'Source and adaptations use CC-BY-SA-3.0. '
                    '[Original source credits](../../../Textures/CMU14/ThreeD/ColonyArchitecture/LICENSE.txt) · '
                    '[License](https://creativecommons.org/licenses/by-sa/3.0/).\n', encoding='utf-8')
    bm.surfaces.load_surfaces.cache_clear()
    models = bm.load_models(OUTPUT)
    print(f'{len(models)} models, {len(entries)-len(models)} surfaces, {len(models)*256} corner masks verified.')


if __name__ == '__main__':
    main()
