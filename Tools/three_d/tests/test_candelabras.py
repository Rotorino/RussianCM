# CMU14 - map fixture review.
import unittest

from author_map_candelabras import ART, MODEL, STATE, ON
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class CandelabraTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lamp, = load_yaml(MODEL.read_bytes())
        cls.stock = dict(HandheldLight={}, ToggleableVisuals=dict(spriteLayer='light'),
                         Sprite=dict(sprite=ART, layers=[dict(state=STATE),
                                     dict(state=ON, map=['light'], visible=False)]))

    def test_handheld_toggle_and_frame_clock(self):
        for active in (True, False):
            saved = dict(HandheldLight=dict(activated=active))
            self.assertEqual(saved_pose(self.lamp, self.stock, saved, normalize_tint)[0], ON if active else STATE)
        pose = self.lamp['spriteStates'][ON]
        self.assertEqual(pose['delays'], [.2, .2])
        self.assertNotEqual(*pose['frames'])
        self.assertTrue(all(len(frame['parts']) <= 128 for frame in pose['frames']))

    def test_unknown_appearance_is_not_unlit(self):
        for override in (dict(HandheldLight=dict(activated='unknown')), dict(Sprite=dict(state='other')),
                         dict(Appearance=dict(data={'toggle': True})), dict(ToggleableVisuals={})):
            self.assertIsNone(saved_pose(self.lamp, self.stock, override, normalize_tint)[0])
