"""The Hunter tray owns its empty pose. Live plant graphics own warnings."""
import unittest

import build_models as bm
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class HunterTrayAlerts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = bm.WORLD_SOURCE / 'colony_architecture_hunter_trays.yml'
        cls.model = next(m for m in load_yaml(path.read_bytes()) if m['id'] == 'CMU3DHunterGrowingTray')

    def setUp(self):
        sprite = dict(sprite=self.model['referenceRsi'], state='soil', noRot=True, snapCardinals=False,
                      enableOverrideDir=True, overrideDir='South',
                      layers=[dict(state='yautja_tray'), dict(state='over_lowwater3', visible=False)])
        self.defaults = dict(Sprite=sprite, PlantTray=dict(drawWarnings=True))

    def pose(self, saved):
        return saved_pose(self.model, self.defaults, saved, normalize_tint)[0]

    def test_only_empty_stock_pose(self):
        self.assertEqual(self.pose({'Transform': {}}), 'yautja_tray')
        for change in (dict(PlantTray=dict(waterLevel=0)), dict(Appearance={}), dict(PlantTrayVisuals={}),
                       dict(GenericVisualizer={}), dict(Sprite=dict(enableOverrideDir=False))):
            self.assertIsNone(self.pose(change))
        self.defaults['Sprite']['layers'][1]['visible'] = True
        self.assertIsNone(self.pose({}))

    def test_nonstock_fill(self):
        for field in ('nutritionLevel', 'waterLevel'):
            self.defaults['PlantTray'][field] = 100
            self.assertEqual(self.pose({}), 'yautja_tray')
            self.defaults['PlantTray'][field] = 0
            self.assertIsNone(self.pose({}))
            del self.defaults['PlantTray'][field]
