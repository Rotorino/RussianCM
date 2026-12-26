"""Automated medical vendors use two normally shaded layers."""
import unittest

from author_map_medvendors import MODEL, OWNERS, RSI, STATE
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class MedicalVendorTest(unittest.TestCase):
    def test_cabinet_and_display(self):
        model, = load_yaml(MODEL.read_bytes())
        self.assertEqual(model['sourcePrototypes'], OWNERS)
        display = model['spriteStates'][STATE]
        self.assertEqual(display['delays'], [.5, .5])
        self.assertNotEqual(*display['frames'])
        for frame in display['frames']:
            self.assertFalse(any(p.get('unshaded') for p in frame['parts']))
        for overlay, expected in [({}, STATE), (dict(shader='unshaded'), None), (dict(visible=False), None)]:
            layers = [dict(state='off'), dict(state=STATE, **overlay)]
            defaults = dict(CMAutomatedVendor={}, Sprite=dict(sprite=RSI, layers=layers))
            self.assertEqual(saved_pose(model, defaults, dict(Transform={}), normalize_tint)[0], expected)
            self.assertIsNone(saved_pose(model, defaults, dict(Appearance={}), normalize_tint)[0])
