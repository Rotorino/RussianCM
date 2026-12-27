"""Stock dessert appearance checks."""
import unittest

from author_map_cake import FILLING, MODEL, RECIPES, RSI
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class CakeTest(unittest.TestCase):
    def test_dessert_layers(self):
        entries = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in entries}, set(RECIPES))
        for model in entries:
            owner = model['referencePrototype']
            state, color = RECIPES[owner]
            sprite = dict(sprite=RSI, noRot=False, state=state)
            if color:
                del sprite['state']
                sprite['layers'] = [dict(state=state), dict(state=FILLING, color=color)]
            defaults = dict(Sprite=sprite)
            self.assertEqual(saved_pose(model, defaults, dict(Transform={}), normalize_tint), (state, None))
            self.assertIsNone(saved_pose(model, defaults, dict(Sprite=dict(state='plain')), normalize_tint)[0])
            if color:
                sprite['layers'][1]['color'] = '#ffffff'
                self.assertIsNone(saved_pose(model, defaults, {}, normalize_tint)[0])
