"""Animated neon signs and support choices."""
import unittest

from author_map_neon import FACES, MODEL, RSI
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import fit_neon
from sprite_states import saved_pose


class NeonTest(unittest.TestCase):
    def test_power_layer(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), len(FACES))
        for model in models:
            state, dark, offset = FACES[model['referencePrototype'].removeprefix('RMCOverheadSignNeon')]
            sprite = dict(sprite=RSI, offset=offset, noRot=True,
                          layers=[dict(state=state), dict(state=dark, map=['light'], visible=False)])
            defaults = dict(Sprite=sprite, PointLight={}, RMCReactorPoweredLight={})
            self.assertEqual(saved_pose(model, defaults, dict(Transform={}), normalize_tint), (state, None))
            sprite['layers'][1]['visible'] = True
            self.assertIsNone(saved_pose(model, defaults, {}, normalize_tint)[0])

    def test_same_grid(self):
        sign = dict(id=1, modelId='CMU3DMapNeonMisc', position=[0,0,0], yaw=0, matchKind='exact')
        wall = dict(id=2, modelId='CMU3DHybrisaWall', position=[-1,0,0], yaw=0, matchKind='exact')
        records = {i: dict(components=dict(Transform=dict(parent=i))) for i in (1, 2)}
        library = {wall['modelId']:dict(parts=[dict(min='-0.5,-0.5,0', max='0.5,0.5,2.8')]),
                   sign['modelId']:dict(parts=[dict(min='-0.6,-0.04,2', max='0.6,0.04,2.74'),
                                               dict(min='-0.7,-0.042,2', max='0.7,-0.04,2.74', surface='Face')])}
        fit_neon([sign,wall], library, {}, records)
        self.assertNotIn('renderOffset', sign)
        records[2]['components']['Transform']['parent'] = 1
        fit_neon([sign,wall], library, {}, records)
        self.assertAlmostEqual(sign['renderOffset'][0], .102)
