"""Trace integrated GLBs to their model definitions and original source frames."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import build_models
import surfaces


def source_review(source, manifest, inventory):
    raw_manifest = manifest.read_bytes()
    entries = json.loads(raw_manifest)['models']
    by_id = {entry['id']: entry for entry in entries}
    if len(entries) != len(by_id):
        raise ValueError('Duplicate model ID in the integrated manifest')
    definitions = {}

    def selected_files():
        for path, rows in build_models.model_files(source):
            selected = [row for row in rows or [] if row.get('type') == 'cmu3DModel' and row['id'] in by_id]
            for row in selected:
                definitions[row['id']] = path.relative_to(source).as_posix()
            yield path, selected

    surfaces.SOURCE = source / 'World'
    surfaces.load_surfaces.cache_clear()
    models = build_models.load_models(source, scene_model_ids=set(by_id), parsed_files=selected_files())
    missing = by_id.keys() - definitions.keys()
    if missing:
        raise ValueError(f'Missing model definitions: {sorted(missing)}')
    references = build_models.reference_inventory(models, inventory, build_models.ROOT)
    reviewed = []
    for model in models:
        model_id = model['id']
        entry = by_id[model_id]
        if Path(entry['file']).name != entry['file']:
            raise ValueError(f'Expected a local GLB filename for {model_id}')
        with (manifest.parent / entry['file']).open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != entry['sha256'] or hashlib.sha256(build_models.glb_bytes(model)).hexdigest() != digest:
            raise ValueError(f'{model_id}: GLB, manifest and regenerated definition must match')
        frame, origin = build_models.review_reference(model, references)
        row = {'id': model_id, 'sha256': digest, 'definition': definitions[model_id],
               'sourcePrototypes': model['sourcePrototypes']}
        if frame is None:
            row['outcome'] = 'no source frame'
        else:
            rgba = frame.convert('RGBA')
            row.update(size=rgba.size, source=origin, frameSha256=hashlib.sha256(rgba.tobytes()).hexdigest(),
                       outcome='visible source frame' if rgba.getchannel('A').getbbox() else 'transparent source frame')
        reviewed.append(row)
    return {'manifestSha256': hashlib.sha256(raw_manifest).hexdigest(),
            'scope': 'Source reference and pixel digest for each regenerated model. Geometry and map placement require separate checks.',
            'totals': Counter(row['outcome'] for row in reviewed), 'models': sorted(reviewed, key=lambda row: row['id'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=build_models.SOURCE)
    parser.add_argument('--manifest', type=Path, default=build_models.OUTPUT / 'manifest.json')
    parser.add_argument('--inventory', type=Path, default=build_models.ROOT / 'Tools/three_d/generated/all-maps/inventory.json')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    inventory = {row['id']: row for row in json.loads(args.inventory.read_bytes())['prototypes']}
    result = source_review(args.source, args.manifest, inventory)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(f"{len(result['models']):,} models verified", dict(result['totals']))


if __name__ == '__main__':
    main()
