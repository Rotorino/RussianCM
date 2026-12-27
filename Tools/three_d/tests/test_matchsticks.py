# CMU14 - map fixture review.
import unittest

from author_map_matchsticks import ART, STATE, ON, BURNT, MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class MatchstickTest(unittest.TestCase):
    def test_each_rendered_layer_and_unknown_overlay(self):
        lamp, = load_yaml(MODEL.read_bytes())
        defaults = dict(Sprite=dict(sprite=ART, layers=[dict(state=STATE)]))
        for state in (STATE, ON, BURNT):
            sprite = dict(layers=[dict(state=state)])
            self.assertEqual(saved_pose(lamp, defaults, dict(Sprite=sprite), normalize_tint), (state, None))
            sprite['layers'].append(dict(state=ON))
            self.assertIsNone(saved_pose(lamp, defaults, dict(Sprite=sprite), normalize_tint)[0])

    def test_flame_uses_source_frame_timing(self):
        lamp, = load_yaml(MODEL.read_bytes())
        pose = lamp['spriteStates'][ON]
        self.assertEqual(pose['delays'], [.2]*3)
        self.assertEqual(len(pose['frames']), 3)
        self.assertTrue(all(any(part['label'] == 'Flame' for part in frame['parts']) for frame in pose['frames']))
