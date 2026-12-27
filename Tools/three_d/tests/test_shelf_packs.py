# CMU14 - empty shelf packs use the body layer while the label is hidden.
import unittest

import build_models as bm
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class ShelfPackTest(unittest.TestCase):
    def setUp(self):
        rows = load_yaml((bm.WORLD_SOURCE / 'colony_architecture_hunter_labware.yml').read_bytes())
        self.packs = [row for row in rows if row['id'].startswith('CMU3DHunterShelfCounterBaseItemBloodpack')]
        self.assertEqual(len(self.packs), 3)

    def pose(self, model, saved, **changes):
        sprite = dict(sprite=model['referenceRsi'], noRot=True, enableOverrideDir=True,
                      overrideDir='South', offset=model['sourceSpriteOffset'],
                      layers=[dict(state='bloodpack'), dict(state='blank', map=['enum.BloodPackVisuals.Label'])])
        defaults = dict(Sprite=sprite, BloodPack={'type': 'BloodPack'},
                        SolutionContainerManager={'solutions': {'pack': {'maxVol': 300}}})
        defaults.update(changes)
        return saved_pose(model, defaults, saved, normalize_tint)[0]

    def test_empty(self):
        for model in self.packs:
            self.assertEqual(self.pose(model, {'Transform': {'parent': 1}}), 'bloodpack')

    def test_modified(self):
        for model in self.packs:
            for name in ('Sprite', 'BloodPack', 'SolutionContainerManager', 'Appearance', 'CMUBloodPackType', 'Solution'):
                self.assertIsNone(self.pose(model, {name: {'type': name}}))
            self.assertIsNone(self.pose(model, {}, CMUBloodPackType={}))
            self.assertIsNone(self.pose(model, {}, SolutionContainerManager={'solutions': {'pack': {'maxVol': 300, 'contents': [{}]}}}))
