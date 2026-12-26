"""Dropped cassette shells share art independently of the audio tracks."""
import unittest

from author_map_music import BINDINGS, MODEL, RSI
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class MusicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {r:m for m in load_yaml(MODEL.read_bytes()) for r in m['sourcePrototypes']}

    def test_dropped_variants(self):
        self.assertEqual(len(self.models),15)
        for state,owners in BINDINGS.items():
            for owner in owners:
                defaults = dict(Sprite=dict(sprite=RSI,state=state,drawdepth='Items',noRot=False))
                instance = dict(prototype=owner,matchKind='exact',yaw=.7)
                self.assertTrue(resolve_scene_pose(instance,self.models[owner],defaults,{},normalize_tint))
                self.assertEqual(instance['spriteState'],state)
                self.assertIs(self.models[owner],self.models[owners[0]])

    def test_custom_tape_pivot(self):
        owner = 'RMCCassetteTapeCustom'
        defaults = dict(Sprite=dict(sprite=RSI,state='cassette_gray',drawdepth='Items',noRot=False))
        saved = dict(Sprite=dict(type='Sprite',offset='-0.125,0.1875'))
        instance = dict(prototype=owner,matchKind='exact',yaw=.7)
        self.assertTrue(resolve_scene_pose(instance,self.models[owner],defaults,saved,normalize_tint))
        self.assertIsNone(instance.get('materialOffset'))
        saved['Sprite']['state']='cassette_flip'
        self.assertFalse(resolve_scene_pose(instance,self.models[owner],defaults,saved,normalize_tint))
