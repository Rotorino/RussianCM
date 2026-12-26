"""Fixed floor vessels use source-specific fill levels."""
import unittest
from unittest.mock import patch

from author_map_watertanks import MODEL, RSI
from inventory import load_yaml
from scene import normalize_tint
import solution_glass_states as sg


class FloorTankTest(unittest.TestCase):
    def test_fill_levels(self):
        entries = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in entries}, set(sg.TANKS))
        for model in entries:
            base, prefix, count = sg.TANKS[model['referencePrototype']]
            defs = dict(Sprite=dict(sprite=RSI, noRot=True, layers=[dict(state=base),
                        dict(state=prefix+'1', visible=False, map=['enum.SolutionContainerLayers.Fill'])]),
                        Appearance={}, Solution=dict(id='tank'),
                        SolutionContainerVisuals=dict(maxFillLevels=count, fillBaseName=prefix))
            with patch.object(sg, 'source_solution', return_value=dict(maxVol=count*100)), \
                    patch.object(sg, 'source_reagent', return_value=dict(color='#0064C8')):
                self.assertEqual(len(set(sg.portable_states(model)) - {'saved-default'}), count+1)
                for level in range(count+1):
                    liquid = [dict(ReagentId='Water', Quantity=100*level)] if level else []
                    saved = dict(Solution=dict(solution=dict(reagents=liquid)))
                    pose, reason = sg.saved_pose(model, defs, saved, normalize_tint)
                    self.assertIsNone(reason)
                    self.assertEqual(pose['fillLevel'], level)
                    self.assertEqual(pose['layers'][1]['visible'], bool(level))
                    if level:
                        self.assertEqual(pose['layers'][1]['state'], prefix+str(level))
                        self.assertEqual(pose['layers'][1]['color'], '#0064C8')
                self.assertIsNone(sg.saved_pose(model, defs, dict(Sprite=dict(offset='0.25,0')), normalize_tint)[0])

                self.assertIsNone(sg.saved_pose(model, defs, dict(Sprite=dict(noRot=False)), normalize_tint)[0])
