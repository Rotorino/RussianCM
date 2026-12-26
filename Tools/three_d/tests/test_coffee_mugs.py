"""The printed mug base has a different RSI from its liquid marks."""
import unittest
from unittest.mock import patch

from author_map_coffee_mugs import MODEL
from inventory import load_yaml
from scene import normalize_tint
import solution_glass_states as glasses


class CoffeeMugTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']: m for m in load_yaml(MODEL.read_bytes())}

    def defaults(self, owner):
        return dict(Sprite=dict(sprite=glasses.COFFEE, state='icon', layers=[
                        dict(sprite=glasses.COFFEE_BASES[owner], state='base'),
                        dict(sprite=glasses.COFFEE, state='icon-3', visible=False,
                             map=['enum.SolutionContainerLayers.Fill'])]),
                    Solution=dict(id='drink'), Appearance={},
                    SolutionContainerVisuals=dict(fillBaseName='icon-', maxFillLevels=3, solutionName='drink'))

    @patch.object(glasses, 'source_solution', return_value=dict(maxVol=30))
    @patch.object(glasses, 'source_reagent', return_value=dict(color='#FF0000'))
    def test_empty_and_tinted(self, reagent, solution):
        self.assertEqual(set(self.models), set(glasses.COFFEE_BASES))
        for owner, model in self.models.items():
            for level in range(4):
                saved = dict(Solution=dict(solution=dict(reagents=[dict(ReagentId='Dye', Quantity=level*10)]))) if level else {}
                pose, reason = glasses.saved_pose(model, self.defaults(owner), saved, normalize_tint)
                self.assertIsNone(reason)
                base, fill = pose['layers']
                self.assertEqual((base['rsi'], base['state']), (glasses.COFFEE_BASES[owner], 'base'))
                self.assertEqual((fill['visible'], fill['rsi']), (bool(level), glasses.COFFEE))
                if level:
                    self.assertEqual((fill['state'], fill['color'][:7]), (f'icon-{level}', '#FF0000'))
                self.assertEqual(len(glasses.portable_states(model)), 5)

    def test_reject_foreign_art(self):
        for owner, model in self.models.items():
            for i in (0, 1):
                defaults = self.defaults(owner)
                defaults['Sprite']['layers'][i]['sprite'] = glasses.PAPER
                self.assertIsNone(glasses.saved_pose(model, defaults, {}, normalize_tint)[0])
