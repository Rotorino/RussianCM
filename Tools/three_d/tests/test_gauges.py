"""Canisters keep base geometry and use the stock five-level solution visualizer."""
import unittest
from unittest.mock import patch

from author_map_gauges import MODEL, OWNERS, RSI
from inventory import load_yaml
from scene import normalize_tint
import solution_glass_states as sg


class GaugeTest(unittest.TestCase):
    def test_fill_levels(self):
        defs = dict(Sprite=dict(sprite=RSI, noRot=False, layers=[dict(state='icon'),
                    dict(state='minitank1', visible=False, map=['enum.SolutionContainerLayers.Fill'])]),
                    Appearance={}, Solution=dict(id='beaker'),
                    SolutionContainerVisuals=dict(maxFillLevels=5, fillBaseName='minitank'))
        entries = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in entries}, set(OWNERS))
        with patch.object(sg, 'source_solution', return_value=dict(maxVol=180)), \
                patch.object(sg, 'source_reagent', return_value=dict(color='#660000')):
            for model in entries:
                self.assertEqual(len(set(sg.portable_states(model)) - {'saved-default'}), 6)
                for level in range(6):
                    liquid = [dict(ReagentId='WeldingFuel', Quantity=36*level)] if level else []
                    saved = dict(Solution=dict(solution=dict(reagents=liquid)))
                    pose, reason = sg.saved_pose(model, defs, saved, normalize_tint)
                    self.assertIsNone(reason)
                    self.assertEqual(pose['fillLevel'], level)
                    self.assertEqual(pose['layers'][1]['visible'], bool(level))
                    if level:
                        self.assertEqual(pose['layers'][1]['state'], 'minitank'+str(level))
                        self.assertEqual(pose['layers'][1]['color'], '#660000')
                self.assertIsNone(sg.saved_pose(model, defs, dict(Sprite=dict(offset='0.25,0')), normalize_tint)[0])
