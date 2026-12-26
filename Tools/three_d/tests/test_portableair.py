# CMU14 - map fixture review.
"""Coverage of portable tanks and conservative visual-owner selection."""
import unittest

from author_map_portableair import MODEL
from inventory import load_yaml
from portable_tank_states import resolve
from scene import normalize_tint


class PortableTanksTest(unittest.TestCase):
    def test_tank_appearance(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models),7)
        self.assertEqual(sum(bool(p.get('surface')) for m in models for p in m['parts']),1)
        for m in models:
            self.assertLessEqual(len(m['parts']),128)
            sprite = dict(sprite=m['referenceRsi'],noRot=False,state='icon')
            defaults = dict(Sprite=sprite)
            if not m['referencePrototype'].startswith('RMCReagentGasTank'):
                defaults['MaxPressureVisuals'] = {}
                sprite.pop('state')
                sprite['layers'] = [dict(state='icon'),
                                    dict(state='integrity-unshaded-0',visible=False,shader='unshaded'),
                                    dict(state='mask',visible=False)]

            def accepted(**saved):
                item = dict(prototype=m['referencePrototype'],modelId=m['id'],matchKind='exact',yaw=0)
                return resolve(item,m,defaults,dict(components=saved),normalize_tint)

            self.assertTrue(accepted(Transform={}))
            self.assertFalse(accepted(Appearance={}))
            self.assertFalse(accepted(GasTank={}))
            if 'layers' in sprite:
                sprite['layers'][1]['visible'] = True
                self.assertFalse(accepted())
