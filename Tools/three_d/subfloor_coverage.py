"""Audit tile-controlled fixtures that the map inventory classifies as hidden."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import inventory
import scene
from subfloor_visibility import SubfloorVisibility


def census(root, catalog, manifest_bytes):
    targets = {row['id'] for row in catalog['prototypes']
               if row.get('classification') == 'hidden' and 'SubFloorHide' in row.get('components', ())}
    models = json.loads(manifest_bytes)['models']
    bound = {proto for model in models for proto in model['sourcePrototypes']}
    registry, _, _ = inventory.load_prototypes(root, include_art=False)
    resolver = inventory.Resolver(registry['entity'])
    defaults = {proto: inventory.component_map(resolver.resolve(proto)) for proto in targets}
    tiles = {tile['id']: tile for tile in catalog['tiles']}
    sources = {entry['path']: entry for entry in catalog['maps']}
    counts = defaultdict(Counter)
    examples = defaultdict(dict)
    per_map = {}
    for path, entry in sources.items():
        present = targets.intersection(entry['prototypeCounts'])
        if not present:
            continue
        header, records = scene.read_map(root / path, catalog.get('mapPrototypeMigrations', {}))
        # A parent can supply an inherited transform even if it is outside the audited family.
        for proto in {record['prototype'] for record in records.values()} - defaults.keys():
            if proto in registry['entity']:
                defaults[proto] = inventory.component_map(resolver.resolve(proto))
        transforms = scene.WorldTransforms(records, defaults)
        owner = SubfloorVisibility(header, records, defaults, tiles, transforms, scene.decode_chunk,
                                   catalog.get('mapTileMigrations', {}))
        contained = scene.hidden_container_entities(records)
        local = defaultdict(Counter)
        for uid, record in records.items():
            proto = record['prototype']
            if proto not in present:
                continue
            settings = {**defaults[proto]['SubFloorHide'], **record['components'].get('SubFloorHide', {})}
            layers = settings.get('visibleLayers') or []
            if uid in contained:
                status, reason, tile = 'hidden container', 'saved containment', None
            else:
                visible, reason, tile = owner.check(uid, always_visible_layers=layers)
                if visible is None:
                    status = 'unresolved'
                elif visible:
                    status = 'exposed'
                else:
                    status = 'covered with always-visible layer' if layers else 'covered'
            local[proto][status] += 1
            counts[proto][status] += 1
            if status not in examples[proto]:
                examples[proto][status] = dict(path=path, uid=uid, reason=reason, tile=tile, visibleLayers=layers)
        for proto in present:
            if local[proto].total() != entry['prototypeCounts'][proto]:
                raise ValueError(f'Saved placements differ from the inventory for {proto} in {path}')
        per_map[path] = local
    return {
        'scope': 'Distinct saved files. Source tile exposure and persistent visible layers for hidden-classified '
                 'subfloor owners. A visible pipe connection can depend on additional appearance data.',
        'manifestSha256': hashlib.sha256(manifest_bytes).hexdigest(), 'manifestModels': len(models),
        'distinctMapsScanned': len(sources), 'filesContainingTargets': len(per_map),
        'families': [dict(id=proto, integratedExactBinding=proto in bound, counts=counts[proto],
                          examples=examples[proto]) for proto in sorted(counts)],
        'perMap': per_map,
    }


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, default=root / 'Tools/three_d/generated/all-maps/inventory.json')
    parser.add_argument('--manifest', type=Path,
                        default=root / 'Content.CMU/Resources/Models/CMU14/Garrison/manifest.json')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = census(root, json.loads(args.inventory.read_bytes()), args.manifest.read_bytes())
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    totals = Counter()
    for family in report['families']:
        totals.update(family['counts'])
    print(f"{len(report['families'])} prototypes in {report['filesContainingTargets']} source files: {dict(totals)}")


if __name__ == '__main__':
    main()
