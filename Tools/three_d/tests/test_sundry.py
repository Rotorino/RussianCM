"""Saved server maps do not send unowned Sprite.offset data."""
import unittest

from author_map_sundry import MODEL, STOCK
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class SundryTest(unittest.TestCase):
    def test_stock_pivots(self):
        entries = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in entries}, set(STOCK))
        for model in entries:
            owner = model['referencePrototype']
            rsi, state = STOCK[owner]
            defaults = dict(Sprite=dict(sprite=rsi, noRot=False, state=state))
            self.assertEqual(saved_pose(model, defaults, {}, normalize_tint), (state,None))
            if owner == 'AU14MaintenanceJack':
                continue
            entity = dict(modelId=model['id'], prototype=owner, matchKind='exact', yaw=1.570796327)
            offset = dict(Sprite=dict(offset='0.09375,0.15625'))
            self.assertTrue(resolve_scene_pose(entity, model, defaults, offset, normalize_tint))
            self.assertNotIn('materialOffset', entity)
            self.assertIsNone(saved_pose(model, defaults, dict(Sprite=dict(state='unknown')), normalize_tint)[0])
