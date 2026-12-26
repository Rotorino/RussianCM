# CMU14 - map fixture review.
"""The server ignores mapper Sprite, while the live sprite can change state."""
import unittest

from author_map_jarshelves import MODEL, RSI
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class JarShelvesTest(unittest.TestCase):
    def setUp(self):
        self.model, = load_yaml(MODEL.read_bytes())
        self.defaults = dict(Sprite=dict(sprite=RSI,state='jarshelf_9'),Appearance={})

    def test_server_ignored_saved_sprite(self):
        for sprite in ({}, dict(state='jarshelf_0'), dict(state='jarshelf_0',offset='0,0.875')):
            item = dict(prototype='RMCResearchThingies',matchKind='exact',yaw=0)
            self.assertTrue(resolve_scene_pose(item,self.model,self.defaults,dict(Transform={},Sprite=sprite),normalize_tint))
            self.assertEqual(item['spriteState'],'jarshelf_9')
            self.assertNotIn('materialOffset',item)

    def test_owner_fallback(self):
        for saved in (dict(Sprite=dict(state='unknown')),dict(Appearance=dict(data={'x':1}))):
            item = dict(prototype='RMCResearchThingies',matchKind='exact',yaw=0)
            self.assertFalse(resolve_scene_pose(item,self.model,self.defaults,saved,normalize_tint))
