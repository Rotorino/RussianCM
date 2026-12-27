# CMU14 - source state checks for previewed scenery and saved items.
"""Check seeded tree selection against source marker records and exported scene roots."""
import json
import struct
from pathlib import Path
# CMU14 - match the source appearance and saved marker selection.
# CMU14 prior: from planet_tree_preview import preview_trees, valid_tree_preview, TREES
from planet_tree_preview import preview_trees, valid_tree_preview, TREES, TABLE_MARKER
from scene import finite_vector


def check(records, defaults, models, deck, files, seed):
    def sample(key):
        return preview_trees(records, defaults, (key, deck['map']['path']), finite_vector)

    original = {uid: rec for uid, rec in records.items() if rec['prototype'] in TREES}
    chosen = sample(seed)
    # CMU14 - the nested table may legitimately produce zero trees.
    if defaults.get(TABLE_MARKER, {}).get('previewTreeTable'):
        for uid, rec in records.items():
            if rec['prototype'] != TABLE_MARKER:
                continue
            if chosen[uid].get('emptyTreeRoll'):
                assert deck['diagnostics']['excluded'].get('empty_tree_preview')
            else:
                original[uid] = rec
    assert chosen == sample(seed)
    other = sample(seed + 1)
    instances = {row['id']: row for row in deck['instances'] if row.get('treeMarker')}
    assert instances.keys() == original.keys()
    for uid, row in instances.items():
        picked = chosen[uid]
        assert original[uid]['prototype'] == row['treeMarker'] == picked['treeMarker']
        assert row['prototype'] == picked['prototype']
        # CMU14 - match the source appearance and saved marker selection.
        # CMU14 prior: assert row['treeOffset'] == picked['treeOffset'] != other[uid]['treeOffset']
        assert row['treeOffset'] == picked['treeOffset'] != other[uid].get('treeOffset')
        model = models[row['modelId']]
        assert valid_tree_preview(row, model)
        assert not valid_tree_preview(dict(row, treeOffset=[.201, 0]), model)
        # CMU14 - match the source appearance and saved marker selection.
        # CMU14 prior: assert not valid_tree_preview(dict(row, treeMarker='RandomFloraTree'), model)
        assert not valid_tree_preview(dict(row, treeMarker='UnknownTreeMarker'), model)
        base = finite_vector(original[uid]['components']['Transform']['pos'])
        for i in range(2):
            assert abs(row['position'][i] - base[i] - row['treeOffset'][i]) < 1e-6
    for path in files:
        blob = Path(path).read_bytes()
        data = json.loads(blob[20:20+struct.unpack_from('<I', blob, 12)[0]])
        nodes = [n for n in data['nodes'] if n.get('extras', {}).get('treeMarker')]
        assert len(nodes) == len(instances)
        assert {n['extras']['savedUid'] for n in nodes} == set(instances)
        for node in nodes:
            meta = node['extras']
            row = instances[meta['savedUid']]
            assert meta['sourcePrototype'] == row['prototype']
            assert meta['sceneryPreviewSeed'] == seed
            for key in ('treeMarker', 'treeOffset', 'modelId', 'randomSpriteState'):
                assert meta[key] == row[key]
            x, y, z = row['position']
            assert node['translation'] == [x, z, -y]
    return len(instances)
