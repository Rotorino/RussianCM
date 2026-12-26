import unittest
from pathlib import Path

from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import apply
from sprite_states import saved_pose
from wooden_cabinet_states import CRATE_LAYERS


class MedicalCaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[3]
        source = root / 'Content.CMU/Resources/ThreeD/Prototypes/World/colony_architecture_ship_chests.yml'
        cls.model, = [m for m in load_yaml(source.read_bytes()) if m['id'] == 'CMU3DShipWhiteMedicalCase']

    def test_intact_case(self):
        sprite = dict(sprite=self.model['referenceRsi'], noRot=True, layers=[CRATE_LAYERS[0]])
        defaults = dict(Sprite=sprite, CrateOpenable={})
        self.assertEqual(saved_pose(self.model, defaults, {}, normalize_tint), ('base', None))
        for key in ('EntityStorage', 'PaperLabel', 'CrateOpenable', 'Appearance', 'Sprite'):
            self.assertIsNone(saved_pose(self.model, defaults, {key: {}}, normalize_tint)[0])
        sprite['layers'].append(CRATE_LAYERS[1])
        self.assertIsNone(saved_pose(self.model, defaults, {}, normalize_tint)[0])

    def stack(self, other_grid):
        records, defaults, items = {}, {}, []
        for uid, owner in enumerate(('RMCCrateMedicalVendor', 'RMCSecureCaseMedicalBigFirstAid'), 50021):
            self.assertIn(owner, self.model['sourcePrototypes'])
            defaults[owner] = dict(Sprite=dict(noRot=True))
            grid = 2 if uid == 50022 and other_grid else 1
            records[uid] = dict(prototype=owner, components=dict(Transform=dict(parent=grid)))
            items.append(dict(id=uid, prototype=owner, modelId=self.model['id'], matchKind='exact',
                              position=[135.5, 10.5, 0], yaw=0, spriteState='base'))
        apply(items, {self.model['id']: self.model}, {}, records, defaults)
        return items

    def test_shared_position(self):
        lower, upper = self.stack(False)
        self.assertEqual(upper['support']['entity'], lower['id'])
        self.assertAlmostEqual(upper['renderOffset'][2], .414)
        self.assertEqual(upper['position'], lower['position'])

    def test_independent_grids(self):
        self.assertTrue(all(not v.get('support') and not v.get('renderOffset') for v in self.stack(True)))
