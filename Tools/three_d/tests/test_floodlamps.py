# CMU14 - saved fixture artwork and contact validation.
"""Work lights keep the stock toggle and the breakage silhouette separate."""
import unittest

from author_map_floodlamps import ART, MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class FloodlampTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_tubes_follow_only_handheld_activation(self):
        model = self.models['Floodlight']
        defaults = dict(HandheldLight={}, ToggleableVisuals=dict(spriteLayer='light'),
                        Sprite=dict(sprite=ART, layers=[
                            dict(state='floodlight',map=['base']),
                            dict(state='floodlight-on',map=['light'],visible=False,shader='unshaded')]))
        for active in (True,False):
            saved = dict(HandheldLight=dict(activated=active))
            state, reason = saved_pose(model, defaults, saved, normalize_tint)
            self.assertIsNone(reason)
            self.assertEqual(state, 'floodlight-on' if active else 'floodlight')
            parts = model['spriteStates'][state]['frames'][0]['parts']
            self.assertEqual(any(p.get('unshaded') for p in parts),active)
        for saved in (dict(HandheldLight=dict(activated='maybe')), dict(Sprite=dict(state='other')),
                      dict(Appearance=dict(data={'toggle':True})),dict(ToggleableVisuals={})):
            self.assertIsNone(saved_pose(model,defaults,saved,normalize_tint)[0])

    def test_broken_light_keeps_only_the_fractured_tubes(self):
        model = self.models['FloodlightBroken']
        self.assertEqual(set(model['spriteStates']),{'floodlight-broken'})
        self.assertFalse(any(part.get('unshaded') for part in model['parts']))

    def test_toes_clear_adjacent_solaris_stands(self):
        for model in self.models.values():
            low = min(float(str(p['min']).split(',')[0]) for p in model['parts'])
            high = max(float(str(p['max']).split(',')[0]) for p in model['parts'])
            self.assertLess(high-low,.32813)
            self.assertLess(low,-5.5/32)
            self.assertGreater(high,4.5/32)
