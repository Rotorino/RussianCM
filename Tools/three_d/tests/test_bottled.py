"""Separate openable closure and dynamic liquid fill for glass bottles."""
import unittest
from unittest.mock import patch

from author_map_bottled import MODEL, OWNERS, RSI
from inventory import load_yaml
from scene import normalize_tint
import solution_glass_states as sg


class BottleTest(unittest.TestCase):
    def test_closure_and_fill(self):
        key = 'enum.OpenableVisuals.Layer'
        defs = dict(Sprite=dict(sprite=RSI, state='icon', noRot=False,
                    layers=[dict(state='icon_empty', map=[key]),dict(state='fill-5', map=['enum.SolutionContainerLayers.Fill'])]),
                    Appearance={}, Solution=dict(id='drink'), Openable={},
                    GenericVisualizer=dict(visuals={'enum.OpenableVisuals.Opened':{key:{
                        'true':dict(state='icon_open'), 'false':dict(state='icon_empty')}}}),
                    SolutionContainerVisuals=dict(maxFillLevels=5, solutionName='drink', fillBaseName='fill-'))
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in models}, set(OWNERS))
        with patch.object(sg, 'source_solution', return_value=dict(maxVol=60)), \
                patch.object(sg, 'source_reagent', return_value=dict(color='#E3E77B')):
            for model in models:
                self.assertEqual(len(set(sg.portable_states(model)) - {'saved-default'}), 12)
                for opened in (False, True):
                    for level in range(6):
                        data = [dict(ReagentId='Beer', Quantity=12*level)] if level else []
                        saved = dict(Solution=dict(solution=dict(reagents=data)), Openable=dict(opened=opened))
                        pose, reason = sg.saved_pose(model, defs, saved, normalize_tint)
                        self.assertIsNone(reason)
                        self.assertEqual(pose['fillLevel'], level)
                        self.assertEqual(pose['layers'][0]['state'], 'icon_open' if opened else 'icon_empty')
                        self.assertEqual(pose['layers'][1]['visible'], bool(level))
                self.assertIsNone(sg.saved_pose(model, defs, dict(GenericVisualizer={}), normalize_tint)[0])
            owner = 'DrinkBeerBottleFull'
            model = next(m for m in models if m['referencePrototype'] == owner)
            item = dict(prototype=owner, modelId=model['id'], matchKind='exact')
            self.assertTrue(sg.resolve_scene_pose(item, model, defs, dict(Sprite=dict(offset='-0.28125,0.65625')), normalize_tint))
            self.assertNotIn('materialOffset', item)
