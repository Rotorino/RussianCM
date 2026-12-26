"""Generate missing architectural slab materials from all saved CMU map palettes."""
import argparse
from pathlib import Path

from build_tile_materials import build_materials, render_yaml, write_or_check
from inventory import Resolver, load_prototypes, load_yaml

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / 'Content.CMU/Resources/ThreeD/Prototypes/World'
OUTPUT = WORLD / 'colony_architecture_floor_materials.yml'


def map_palette(path):
    with path.open(encoding='utf-8-sig') as stream:
        for line in stream:
            if line.rstrip() == 'tilemap:':
                break
        else:
            raise ValueError(f'No tilemap in {path}')
        for line in stream:
            if not line.startswith('  '):
                break
            key, name = line.strip().split(':', 1)
            if not key.isdecimal():
                raise ValueError(f'Unrecognized tile palette in {path}')
            yield name.strip()


def architectural(sprite):
    # Source directories distinguish construction tiles from outdoor terrain.
    directory = sprite.lower().rsplit('/', 1)[0]
    if '/planet/' in directory:
        filename = Path(sprite).stem.lower()
        if directory.endswith('/asteroid') and (filename == 'plating' or filename.startswith('warning_')):
            return True
        if directory.endswith('/corsat') and filename.startswith('square'):
            return True
        return directory.rsplit('/', 1)[-1] in {
            'wood', 'interior', 'gcircuit', 'shuttle', 'runed_sandstone', 'browndirt_road', 'strata'}
    return not (directory.endswith('/planet') or any(
        keyword in directory for keyword in ('/grass', '/snow', '/dirt', '/asteroid', '/cave', '/desert', '/shepgrass')))


def main(check):
    paths = list((ROOT / 'Content.CMU/Resources/Maps').rglob('*.yml'))
    names = {name for path in paths for name in map_palette(path)}
    kinds, _, _ = load_prototypes(ROOT, include_art=False)
    resolver = Resolver(kinds['tile'])
    aliases = kinds.get('tileAlias', {})
    # The engine rewrites one alias on map deserialization.
    targets = {aliases.get(name, {}).get('target', name) for name in names}
    existing = set()
    for path in WORLD.glob('*.yml'):
        if path == OUTPUT:
            continue
        text = path.read_text(encoding='utf-8-sig')
        if 'type: cmu3DTileMaterial' in text:
            existing.update(row['tile'] for row in load_yaml(text) if row['type'] == 'cmu3DTileMaterial')
    tiles = []
    missing = []
    for name in sorted(targets - existing):
        if name not in kinds['tile']:
            missing.append(name)
            continue
        tile = resolver.resolve(name)
        if tile.get('sprite') and architectural(tile['sprite']):
            tiles.append(tile)
    materials, report = build_materials(ROOT, {'tiles': tiles})
    write_or_check(OUTPUT, render_yaml(materials).replace(b'build_tile_materials.py', b'author_architecture_floors.py'), check)
    print(f'{len(paths)} maps, {len(names)} palette IDs, {len(materials)} supplemental slab materials, '
          f'{report["variantColors"]} variant colors. Unresolved palette IDs: {missing}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    main(parser.parse_args().check)
