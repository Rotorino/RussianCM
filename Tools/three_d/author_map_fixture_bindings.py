"""CMU14: extend audited light models to suffix-only placement variants."""
import argparse
import json
import re
import struct
from pathlib import Path

import yaml

import build_models as bm
from inventory import load_yaml
from map_fixture_batch import FIXTURE_OUTPUT, check_bindings

SOURCE = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/Lighting/lighting.yml'
WORLD = bm.SOURCE / 'World'
# The parent already has an exact binding. Its offset child changes only the
# prototype suffix, so the same existing state-capable assembly is authoritative.
GROUPS = (
    ('garrison_environment.yml', 'CMU3DWallTubeLight', ('RMCLightFixture', 'RMCLightFixtureAlwaysPowered')),
    ('garrison_environment.yml', 'CMU3DSmallWallLight', ('RMCLightFixtureSmall', 'RMCLightFixtureSmallAlwaysPowered')),
    ('garrison_environment.yml', 'CMU3DWallBlueDoubleLight', ('RMCLightFixtureBlueDoubleAlwaysPowered',)),
    ('garrison_tube_lights.yml', 'CMU3DWallDoubleTubeLight', ('RMCLightFixtureDoubleAlwaysPowered',)),
    ('garrison_small_lights.yml', 'CMU3DSmallBlueWallLight', ('RMCLightFixtureSmallBlue',)),
    ('garrison_small_lights.yml', 'CMU3DSmallRedWallLight', ('RMCLightFixtureSmallRedAlwaysPowered',)),
    ('garrison_small_lights.yml', 'CMU3DSmallEmptyWallLight', ('RMCLightFixtureSmallEmpty',)),
)


def glb_content(binary):
    size, = struct.unpack_from('<I', binary, 12)
    doc = json.loads(binary[20:20+size])
    doc['extras'].pop('sourcePrototypes')
    return doc, binary[20+size:]


def extend_existing(path, uid, parents, refs, check):
    data = path.read_bytes()
    rows = yaml.load(data, Loader=yaml.CSafeLoader)
    entry = next(m for m in rows if m['id'] == uid)
    assert all(p in entry['sourcePrototypes'] for p in parents)
    assert not any(set(refs).intersection(m.get('sourcePrototypes', []))
                   for m in rows if m['type'] == 'cmu3DModel' and m['id'] != uid)
    check_bindings(path, [{'sourcePrototypes': refs}])
    missing = [r for r in refs if r not in entry['sourcePrototypes']]
    if check:
        assert not missing, missing
    elif missing:
        # Append to only the target list, retaining comments, numeric
        # formatting, anchors and original line endings in the source file.
        start = re.search(rb'^  id: ' + uid.encode() + rb'\r?$', data, re.M).end()
        match = re.search(rb'^  sourcePrototypes:\r?\n(?:  - [\w-]+\r?\n)+', data[start:], re.M)
        stop = start + match.end()
        newline = b'\r\n' if b'\r\n' in match[0] else b'\n'
        path.write_bytes(data[:stop] + b''.join(b'  - ' + r.encode() + newline for r in missing) + data[stop:])
        entry['sourcePrototypes'].extend(missing)
    model = bm.validate_model(entry)
    destination = FIXTURE_OUTPUT / (uid + '.glb')
    old = (destination if check or destination.exists() else bm.OUTPUT / destination.name).read_bytes()
    new = bm.glb_bytes(model)
    assert glb_content(old) == glb_content(new), f'Existing geometry changed: {uid}'
    if check:
        assert old == new, uid
    elif old != new or not destination.exists():
        FIXTURE_OUTPUT.mkdir(exist_ok=True, parents=True)
        destination.write_bytes(new)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    protos = {p['id']: p for p in load_yaml(SOURCE.read_text(encoding='utf-8'))}
    for filename, uid, parents in GROUPS:
        refs = [p + 'Offset' for p in parents]
        for parent, ref in zip(parents, refs):
            assert protos[ref]['parent'] == parent
            assert not (set(protos[ref]) - {'type', 'id', 'parent', 'suffix'}), ref
        extend_existing(WORLD / filename, uid, parents, refs, check)

    extend_from_sources('map_storage_bindings.yml', check)


def extend_from_sources(filename, check):
    batches = yaml.safe_load(Path(__file__).with_name(filename).read_bytes())
    for batch in batches:
        targets = {}
        for source, bindings in batch['entitySources'].items():
            definitions = {p.get('id'):p for p in load_yaml((bm.ROOT/source).read_text(encoding='utf-8-sig'))
                           if isinstance(p.get('id'),str)}
            for ref, parent in bindings.items():
                entity = definitions[ref]
                assert entity['parent'] == parent
                assert not (set(entity) - {'id','name','type','parent','description','suffix','categories','components'}), ref
                # These overrides change contents, access, or destruction.
                # Any sprite, presentation owner, or transform change needs its own review.
                assert all(c['type'] in {'StorageFill','AccessReader','Destructible'}
                           for c in entity.get('components',[])), ref
                targets[ref] = parent
        extend_existing(WORLD / batch['file'], batch['model'], targets.values(), sorted(targets), check)



if __name__ == '__main__':
    main()
