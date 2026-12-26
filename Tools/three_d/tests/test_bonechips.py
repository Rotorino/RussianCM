# CMU14 - saved fixture artwork and contact validation.
import unittest

from author_map_bonechips import ART, MODEL, PROTOTYPES, STATE
from fragment_placement import PREFIX, settle_fragments
from inventory import component_map, load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class BoneChipTest(unittest.TestCase):
    def test_tint_offsets_and_unmapped_selection(self):
        rows = {e['id']: e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type') == 'entity'}
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 9)
        for model in models:
            row = rows[model['referencePrototype']]
            sprite = {**component_map(rows[row['parent']])['Sprite'], **component_map(row)['Sprite']}
            self.assertEqual(model['referenceRsi'], ART)
            self.assertEqual(vector(model['groundOffset']), vector(sprite.get('offset', '0,0')))
            self.assertEqual(sprite['layers'], [dict(state=STATE, color=model['referenceTint'])])
            self.assertEqual(saved_pose(model, dict(Sprite=sprite), {}, normalize_tint), (STATE, None))
            other = dict(sprite, layers=[dict(state='large')])
            self.assertIsNone(saved_pose(model, dict(Sprite=other), {}, normalize_tint)[0])

    def test_scatter_straddles_border_and_deck(self):
        def piece(x, top):
            return dict(min=[x, 0, 0], max=[x+.1, .1, top])
        models = {PREFIX: dict(parts=[piece(0, .02), piece(.1, .02)]),
                  'rim': dict(parts=[piece(0, .05)]), 'other': dict(parts=[piece(.1, .05)])}
        items = [dict(id=i, modelId=m, position=[0, 0, 0], yaw=0) for i, m in enumerate(models)]
        items[0]['renderOffset'] = [0, 0, .052]
        records = {i: dict(components=dict(Transform=dict(parent=int(i == 2)))) for i in range(3)}
        variants = {}
        settle_fragments(items, models, variants, records, set(models))
        high, low = variants[items[0]['geometryKey']]
        self.assertAlmostEqual(high['min'][2], 0)
        self.assertAlmostEqual(low['min'][2], -.052)
        self.assertEqual(items[0]['support']['hosts'], [1])
        self.assertEqual(models[PREFIX]['parts'][1]['min'][2], 0)
