"""Classify outstanding saved fixtures by observed round-start container membership."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import scene


def classify(rows, capture, read):
    expected = {row['id']: row for row in rows}
    placements = defaultdict(dict)
    receipts = {}
    for path, sample in sorted(capture['maps'].items()):
        records = read(path, sample)
        hidden = scene.hidden_container_entities(records)
        hosts = {}
        for uid, record in records.items():
            containers = record['components'].get('ContainerContainer', {}).get('containers', {}) or {}
            for name, slot in containers.items():
                if not isinstance(slot, dict) or slot.get('showEnts', False):
                    continue
                for child in (slot.get('ent'), *(slot.get('ents') or [])):
                    if child in hidden:
                        hosts[child] = (uid, name)
        released = {row['uid'] for row in sample['released']}
        stored = {row['uid'] for row in sample['stored']}
        totals = Counter()
        for uid, record in records.items():
            proto = record['prototype']
            if proto not in expected:
                continue
            item = {'uid': uid}
            if 'savedPrototype' in record:
                item['savedPrototype'] = record['savedPrototype']
            if uid in hidden:
                child = uid
                seen = set()
                while child not in hosts:
                    if child in seen:
                        raise ValueError(f'Container cycle in {path} at {child}')
                    seen.add(child)
                    child = records[child]['components']['Transform']['parent']
                host, slot = hosts[child]
                item.update(host=host, hostPrototype=records[host]['prototype'], container=slot)
                if child != uid:
                    item['hiddenAncestor'] = child
            if uid in released or uid in stored:
                item['roundStart'] = 'released' if uid in released else 'stored'
            if 'Sprite' in record['components']:
                item['savedSprite'] = record['components']['Sprite']
            placements[proto].setdefault(path, []).append(item)
            totals['contained' if uid in hidden else 'exposed'] += 1
        receipts[path] = dict(sha256=sample['sha256'], contained=totals['contained'], exposed=totals['exposed'])
    ranked = []
    for proto, row in expected.items():
        sites = placements[proto]
        total = sum(map(len, sites.values()))
        migrated = sum('savedPrototype' in item for group in sites.values() for item in group)
        if total - migrated != row['placements']:
            raise ValueError(f"{proto} has {total - migrated} direct instances, inventory expected {row['placements']}")
        exposed = sum('host' not in item for group in sites.values() for item in group)
        ranked.append(dict(id=proto, sprite=row.get('sprite'), route=row['route'], exposed=exposed,
                           contained=total-exposed, migrated=migrated, sites=sites))
    return dict(scope='Outstanding saved fixture candidates. Exposed means outside a hidden container after '
                      'round-start storage adjustments. Visibility, visualizer state and model ownership still need review.',
                maps=receipts, records=sorted(ranked, key=lambda row: (-row['exposed'], row['id'])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('queue', type=Path)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    capture = json.loads(scene.DEFAULT_STORAGE_CAPTURE.read_bytes())
    migrations = json.loads(args.inventory.read_bytes())['mapPrototypeMigrations']
    rows = json.loads(args.queue.read_bytes())['unboundCandidates']

    def read(path, sample):
        source = args.root / path
        _, records = scene.read_map(source, migrations)
        scene.apply_round_start_storage(source, path, records, capture)
        return records

    report = classify(rows, capture, read)
    args.output.write_bytes((json.dumps(report, indent=2) + '\n').encode())


if __name__ == '__main__':
    main()
