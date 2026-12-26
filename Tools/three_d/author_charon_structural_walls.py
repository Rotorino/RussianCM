"""Author connected Charon structural walls from their original corner sheets."""
import json
import yaml

import author_colony_architecture as arch
from inventory import Resolver, component_map, load_yaml

GROUPS = (
    ('Charon colony wall', ['CMUWallCharonsCrucible']),
    ('Charon reinforced wall', ['CMUWallCharonsCrucibleReinforced', 'CMUWallCharonsCrucibleHull']),
    ('Ancient stone wall', ['CMUWallEngineerRuins', 'CMUWallEngineerRuinsHull']),
    ('Carved stone wall', ['CMUWallEngineerRuinsCarved']),
)

SOURCES = (
    'Resources/Prototypes/_RMC14/Entities/Structures/Base/base_structure.yml',
    'Resources/Prototypes/_RMC14/Entities/Structures/Walls/walls.yml',
    'Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/CharonsCrucible/walls.yml',
)


def build(root, destination):
    entities = {}
    for path in SOURCES:
        for item in load_yaml((root / path).read_text(encoding='utf-8-sig')):
            if item.get('type') == 'entity':
                entities[item['id']] = item
    resolver = Resolver(entities)
    resources = destination / 'Content.CMU/Resources'
    textures = resources / 'Textures/CMU14/ThreeD/CharonArchitecture'
    reference = textures / 'reference.rsi'
    reference.mkdir(parents=True, exist_ok=True)
    indices = iter(range(31500, 31591))
    rows, refs, credits = [], [], []
    previous = arch.TEXTURES, arch.REFERENCE
    try:
        arch.TEXTURES, arch.REFERENCE = textures, reference
        for label, prototypes in GROUPS:
            primary = component_map(resolver.resolve(prototypes[0]))
            smooth = primary['IconSmooth']
            rsi = primary['Sprite']['sprite']
            assert smooth.get('mode', 'Corners') == 'Corners' and smooth['key'] == 'walls'
            for owner in prototypes:
                components = component_map(resolver.resolve(owner))
                assert components['IconSmooth'] == smooth
                sprite = components['Sprite']
                assert sprite['sprite'] == rsi and sprite.get('color', '#FFFFFF') == '#FFFFFF'
                assert not sprite.get('noRot') and not sprite.get('layers')
            model, surfaces, meta = arch.make_model(
                label, prototypes, rsi, smooth['base'], lambda _: next(indices), '#FFFFFF')
            assert meta['license'] == 'CC-BY-SA-3.0'
            if meta['copyright'] not in credits:
                credits.append(meta['copyright'])
            for surface in surfaces:
                surface['texture'] = surface['texture'].replace('/ColonyArchitecture/', '/CharonArchitecture/')
            model['referenceRsi'] = 'CMU14/ThreeD/CharonArchitecture/reference.rsi'
            model['description'] = ('Connected crown from the original ' + smooth['base'] +
                                    ' sprites. Panel depth and wall height are inferred.')
            refs.append(dict(name=prototypes[0]))
            rows.extend([model, *surfaces])
    finally:
        arch.TEXTURES, arch.REFERENCE = previous
    assert next(indices, None) is None
    credits.append('CMU 3D wall faces and connected crowns use crops of the original Charon artwork.')
    attribution = '\n'.join(credits)
    (textures / 'LICENSE.txt').write_text('CC-BY-SA-3.0\n' + attribution + '\n', encoding='utf-8')
    metadata = dict(version=1, license='CC-BY-SA-3.0', copyright=attribution,
                    size=dict(x=32, y=32), states=refs)
    (reference / 'meta.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    path = resources / 'ThreeD/Prototypes/World/colony_architecture_charon_walls.yml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(rows, sort_keys=False, width=110), encoding='utf-8')


if __name__ == '__main__':
    build(arch.ROOT, arch.ROOT)
