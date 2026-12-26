"""Check flask and canteen bindings against default dropped sprites."""
import unittest

from author_map_flasks import MODEL, STOCK
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class FlasksTest(unittest.TestCase):
    def test_dropped_shapes(self):
        models = {m['referencePrototype']: m for m in load_yaml(MODEL.read_bytes())}
        self.assertEqual(set(models), set(STOCK))
        for owner, (rsi, state) in STOCK.items():
            model = models[owner]
            sprite = dict(state=state, sprite=rsi, noRot=False)
            self.assertEqual(saved_pose(model, dict(Sprite=sprite), {}, normalize_tint), (state, None))
            self.assertIsNone(saved_pose(model, dict(Sprite=sprite), dict(Sprite=dict(state='other')),
                                         normalize_tint)[0])
            self.assertEqual(model['sourcePrototypes'], [owner])
            self.assertTrue(model['id'].startswith('CMU3DMapSundry'))
            self.assertTrue({'Cap', 'Body', 'Foot'} <= {part['label'] for part in model['parts']})
