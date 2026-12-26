# CMU14 - saved fixture artwork and contact validation.
"""Split a container-filtered fixture queue by stock floor and layer visibility."""
from collections import Counter


def review(cases, definitions, visibility, records):
    results = []
    for uid in sorted(cases):
        record = records[uid]
        prototype = record['prototype']
        stock = definitions[prototype]
        saved = record['components']
        settings = {**stock['SubFloorHide'], **saved.get('SubFloorHide', {})}
        sprite = {**stock['Sprite'], **saved.get('Sprite', {})}
        layers = settings.get('visibleLayers') or []
        mapped = {k for layer in sprite.get('layers', []) for k in layer.get('map', [])}
        revealed, reason, tile = visibility.check(uid, always_visible_layers=layers)
        retained = sorted(mapped.intersection(layers))
        if revealed is None or 'Sprite' in record.get('missingComponents', ()):
            disposition = 'unresolved'
        elif revealed:
            disposition = 'exposed'
        elif retained:
            disposition = 'visible layers'
        elif layers:
            disposition = 'unresolved'
        else:
            disposition = 'concealed'
        results.append(dict(uid=uid, owner=prototype, tile=tile, reason=reason,
                            disposition=disposition, retainedKeys=retained if not revealed else []))
    return results


def reconcile(queue, report):
    checked = Counter(row['owner'] for rows in report.values() for row in rows)
    concealed = Counter(row['owner'] for rows in report.values() for row in rows
                        if row['disposition'] == 'concealed')
    remaining = []
    for item in queue:
        owner = item['id']
        if owner in checked and checked.pop(owner) != item['exposed']:
            raise ValueError(f'Incomplete subfloor census for {owner}')
        count = item['exposed'] - concealed[owner]
        if count:
            remaining.append(dict(item, exposed=count))
    if checked:
        raise ValueError(f'Unknown owners in subfloor census {sorted(checked)}')
    return remaining
