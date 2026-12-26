"""Generate the connected dark prefabricated wall from its four-direction Shiva source sheets."""
import json
from pathlib import Path

import yaml

import author_colony_architecture as arch
from inventory import component_map, load_yaml, Resolver

OWNER = 'CMUWallShivaFabDark'
GROUP = 'ShivaPrefab'
FIRST_SLOT = 31735
SOURCES = (
    'Resources/Prototypes/_RMC14/Entities/Structures/Base/base_structure.yml',
    'Resources/Prototypes/_RMC14/Entities/Structures/Walls/walls.yml',
    'Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/ShivasSnowball/walls.yml',
)


def build(root: Path, destination: Path):
    entities = {}
    for path in SOURCES:
        for row in load_yaml((root / path).read_text(encoding='utf-8-sig')):
            if row.get('type') == 'entity':
                entities[row['id']] = row
    components = component_map(Resolver(entities).resolve(OWNER))
    sprite, smooth = components['Sprite'], components['IconSmooth']
    assert smooth.get('mode', 'Corners') == 'Corners' and smooth['key'] == 'walls'
    assert set(smooth['additionalKeys']) == {'windows', 'doors'}
    assert sprite['state'] == smooth['base'] == 'shiva_fab_dark'
    assert sprite.get('color', '#FFFFFF') == '#FFFFFF' and not sprite.get('layers') and not sprite.get('noRot')
    assert sprite['sprite'] == 'CMU14/Structures/ShivasSnowball/shiva_turfs.rsi'
    resources = destination / 'Content.CMU/Resources'
    textures = resources / 'Textures/CMU14/ThreeD' / GROUP
    reference = textures / 'reference.rsi'
    reference.mkdir(parents=True, exist_ok=True)
    slots = iter(range(FIRST_SLOT, FIRST_SLOT + 35))
    previous = arch.TEXTURES, arch.REFERENCE, arch.bm.ROOT
    try:
        arch.TEXTURES, arch.REFERENCE, arch.bm.ROOT = textures, reference, root
        model, surfaces, meta = arch.make_model(
            'Dark prefabricated wall', [OWNER], sprite['sprite'], smooth['base'], lambda _: next(slots), '#FFFFFF')
    finally:
        arch.TEXTURES, arch.REFERENCE, arch.bm.ROOT = previous
    model['referenceRsi'] = f'CMU14/ThreeD/{GROUP}/reference.rsi'
    model['description'] = ('The connected top uses the original Shiva corner tiles. The sides use the '
                            'east-west wall image. Recess depth and wall height are inferred.')
    for surface in surfaces:
        surface['texture'] = surface['texture'].replace('/ColonyArchitecture/', f'/{GROUP}/')
    assert meta['license'] == 'CC-BY-SA-3.0'
    attribution = meta['copyright'] + '\nCMU 3D wall faces and connected corners use crops of the original tiles.'
    (textures / 'LICENSE.txt').write_text(meta['license'] + '\n' + attribution + '\n', encoding='utf-8')
    metadata = dict(version=1, license=meta['license'], copyright=attribution,
                    size=dict(x=32, y=32), states=[dict(name=OWNER)])
    (reference / 'meta.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    path = resources / 'ThreeD/Prototypes/World/colony_architecture_shiva_prefab.yml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump([model, *surfaces], sort_keys=False, width=110), encoding='utf-8')
    return model, surfaces


if __name__ == '__main__':
    build(arch.ROOT, arch.ROOT)
