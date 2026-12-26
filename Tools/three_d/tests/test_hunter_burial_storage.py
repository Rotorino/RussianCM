"""Saved Hunter storage doors select the correct frame on both deck heights."""
import unittest

import build_models as bm
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class HunterBurialStorageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = bm.WORLD_SOURCE / 'colony_architecture_hunter_burial_cases.yml'
        cls.models = [row for row in load_yaml(source.read_bytes()) if row['type'] == 'cmu3DModel']

    def resolve(self, model, saved):
        default = dict(Sprite=dict(type='Sprite', sprite=model['referenceRsi'], noRot=True,
                                   offset='0,0.1563', enableOverrideDir=True, overrideDir='South',
                                   layers=[dict(state='pred_coffin', map=['enum.StorageVisualLayers.Door'])]),
                       EntityStorage=dict(type='EntityStorage'),
                       EntityStorageVisuals=dict(stateDoorClosed='pred_coffin', stateDoorOpen='pred_coffin_open'))
        return saved_pose(model, default, saved, normalize_tint)

    def test_storage_door(self):
        self.assertEqual(len(self.models), 2)
        for model in self.models:
            for opened, expected in [(None, 'pred_coffin'), (False, 'pred_coffin'), (True, 'pred_coffin_open')]:
                saved = dict(Transform={})
                if opened is not None:
                    saved['EntityStorage'] = dict(type='EntityStorage', open=opened)
                self.assertEqual(self.resolve(model, saved), (expected, None))

    def test_unknown_door_falls_back(self):
        for model in self.models:
            for saved in [dict(EntityStorage=dict(open='yes')), dict(EntityStorage=dict(open=False, other=1)),
                          dict(EntityStorageVisuals=dict(stateDoorClosed='other'))]:
                state, reason = self.resolve(model, saved)
                self.assertIsNone(state)
                self.assertTrue(reason)
