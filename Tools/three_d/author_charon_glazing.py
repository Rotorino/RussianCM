"""Build Charon glazing using the colony renderer's connected window profiles."""
import yaml

import author_colony_glazing as glazing
from inventory import Resolver, component_map, load_yaml

SOURCES = (
    'Resources/Prototypes/Entities/Structures/base_structure.yml',
    'Resources/Prototypes/_RMC14/Entities/Structures/Base/base_structure.yml',
    'Resources/Prototypes/_RMC14/Entities/Structures/Windows/windows.yml',
    'Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/CharonsCrucible/windows.yml',
)
WINDOWS = (
    ('Teal', 'Teal colony', 95),
    ('Orange', 'Orange colony', 95),
    ('TealReinforced', 'Reinforced teal', 112),
    ('OrangeReinforced', 'Reinforced orange', 112),
    ('OrangeAltReinforced', 'Reinforced amber', 112),
)


def resolve_windows(root):
    kinds = {}
    for path in SOURCES:
        for entry in load_yaml((root / path).read_text(encoding='utf-8-sig')):
            if entry['type'] == 'entity':
                kinds[entry['id']] = entry
    resolver = Resolver(kinds)
    return {'CMUWindowCharonsCrucible' + suffix:
            component_map(resolver.resolve('CMUWindowCharonsCrucible' + suffix))
            for suffix, _, _ in WINDOWS}


def build(root, destination):
    components = resolve_windows(root)
    rows, credits = [], []
    for suffix, name, opacity in WINDOWS:
        proto = 'CMUWindowCharonsCrucible' + suffix
        resolved = components[proto]
        assert resolved['Transform']['anchored'] and resolved['IconSmooth']['key'] == 'windows'
        model, meta, state = glazing.assembly('Charon ' + name, 22, 5, opacity, [proto], [resolved])
        assert model['referenceState'] == state + '0' == resolved['Sprite']['state']
        assert model['referenceRsi'].startswith('CMU14/Structures/CharonsCrucible/')
        model['description'] = model['description'].replace('SOURCES_COLONY_WINDOWS', 'SOURCES_CHARON_WINDOWS')
        rows.append(model)
        credits.append(f"- `{proto}` uses `{model['referenceRsi']}`, states `{state}0` through `{state}15`. "
                       f"{meta['license']}. {meta['copyright']}")
    resources = destination / 'Content.CMU/Resources'
    path = resources / 'ThreeD/Prototypes/World/colony_architecture_charon_windows.yml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(rows, sort_keys=False, width=110), encoding='utf-8')
    note = resources / 'Models/CMU14/Garrison/SOURCES_CHARON_WINDOWS.md'
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("# Charon's Crucible windows\n\n"
                    "The sills and glass use the colors of the joined sprite. The jambs use the "
                    "isolated frame. The colony window profiles supply inferred height, depth and opacity.\n\n"
                    + '\n'.join(credits) + '\n', encoding='utf-8')


if __name__ == '__main__':
    build(glazing.bm.ROOT, glazing.bm.ROOT)
