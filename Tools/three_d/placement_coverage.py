"""Count actual rendered and omitted placements in an exported CMU map library."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct


def map_decks(glb, report_file):
    with glb.open('rb') as stream:
        signature, version, length, size, chunk = struct.unpack('<4sIII4s', stream.read(20))
        if (signature, version, chunk) != (b'glTF', 2, b'JSON') or length != glb.stat().st_size:
            raise ValueError(f'Invalid GLB header in {glb.name}')
        document = json.loads(stream.read(size))
        stream.seek(0)
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if glb.stem.rsplit('-', 1)[-1] != digest[:20]:
        raise ValueError(f'Content digest differs from the map filename: {glb.name}')
    report = json.loads(report_file.read_bytes())
    if report != document['extras']:
        raise ValueError(f'Placement report differs from the GLB: {glb.name}')

    decks = {}
    nodes = document['nodes']
    for root in document['scenes'][document.get('scene', 0)]['nodes']:
        deck = nodes[root]
        level = deck['extras']['level']
        if level in decks:
            raise ValueError(f'Duplicate deck {level} in {glb.name}')
        counts = Counter()
        decks[level] = deck['extras']['sourceMap'], counts
        for child in deck.get('children', []):
            entity = nodes[child].get('extras', {})
            if 'savedUid' in entity:
                counts[entity['sourcePrototype'], 'rendered', entity['matchKind']] += 1
    if set(decks) != set(report['exportedLevels']):
        raise ValueError(f'Deck list differs from the report: {glb.name}')
    rendered = sum(counts.total() for _, counts in decks.values())
    omitted = 0
    for row in report['omissions']:
        counts = decks[row['level']][1]
        counts[row['prototype'], 'omitted', row['reason']] += row['placements']
        omitted += row['placements']
    if (rendered, omitted) != (report['exportedEntities'], report['omittedEntities']):
        raise ValueError(f'Placement counts differ from the report: {glb.name}')
    return decks.values()


def summary(counts):
    by_prototype = {}
    totals = Counter()
    for (prototype, result, detail), count in counts.items():
        row = by_prototype.setdefault(prototype, {'id': prototype, 'rendered': 0, 'omitted': 0,
                                                  'matchKinds': {}, 'omissionReasons': {}})
        row[result] += count
        row['matchKinds' if result == 'rendered' else 'omissionReasons'][detail] = count
        totals[result] += count
    return {'rendered': totals['rendered'], 'omitted': totals['omitted'],
            'prototypes': sorted(by_prototype.values(), key=lambda row: (-row['omitted'], row['id']))}


def placement_coverage(directory):
    configured = Counter()
    sources = {}
    different = set()
    used = set()
    deck_uses = 0
    for line in (directory / 'README.md').read_text(encoding='utf-8-sig').splitlines():
        if not line.startswith('| ['):
            continue
        links = re.findall(r'\]\(([^)]+)\)', line)
        if (len(links) != 2 or any(Path(link).name != link for link in links)
                or not links[0].endswith('.glb') or links[1] != links[0][:-4] + '.json'):
            raise ValueError(f'Invalid map index row: {line}')
        if links[0] in used:
            raise ValueError(f'Duplicate map in index: {links[0]}')
        used.add(links[0])
        for path, counts in map_decks(directory / links[0], directory / links[1]):
            deck_uses += 1
            configured.update(counts)
            if sources.setdefault(path, counts) != counts:
                different.add(path)
    if not used:
        raise ValueError(f'No maps linked by {directory / "README.md"}')
    distinct = Counter()
    if not different:
        for counts in sources.values():
            distinct.update(counts)
    return {'maps': len(used), 'deckUses': deck_uses, 'sourceFiles': len(sources),
            'configured': summary(configured), 'distinct': None if different else summary(distinct),
            'sharedSourcesWithDifferentCoverage': sorted(different)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map_library', type=Path, help='Directory containing the exported map index.')
    parser.add_argument('--output', type=Path, required=True, help='Write the placement counts to this JSON file.')
    args = parser.parse_args()
    result = placement_coverage(args.map_library)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(f"{result['maps']} maps, {result['deckUses']} deck uses, "
          f"{result['configured']['rendered']:,} rendered, {result['configured']['omitted']:,} omitted")


if __name__ == '__main__':
    main()
