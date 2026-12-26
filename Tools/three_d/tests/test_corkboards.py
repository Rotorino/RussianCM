# CMU14
import unittest

from author_map_corkboards import ART, ID, MODEL, OWNER, STATE
from inventory import load_yaml
from sprite_states import resolve_scene_pose


class CorkBoardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, = load_yaml(MODEL.read_bytes())
        cls.stock = dict(Sprite=dict(type='Sprite',sprite=ART,drawdepth='WallMountedItems',
                                     layers=[dict(state=STATE),dict(state='notice-0',
                                                                   map=['enum.StorageFillLayers.Fill'])]),
                         Appearance=dict(type='Appearance'))

    def test_wall_offset(self):
        for sprite in [None,dict(type='Sprite',offset='0,0.9375')]:
            item = dict(prototype=OWNER,matchKind='exact',modelId=ID)
            saved = dict(Transform={})
            if sprite:
                saved['Sprite'] = sprite
            self.assertTrue(resolve_scene_pose(item,self.model,self.stock,saved,str))
            self.assertEqual(item['spriteState'], STATE)
            if sprite:
                self.assertEqual(item['initializedSpriteOffset'], [0,0])

    def test_unknown_changes_fall_back(self):
        for change in [dict(Sprite=dict(offset='0.3,0')),dict(Sprite=dict(state='notice-1')),
                       dict(Appearance={}), dict(StorageFillVisualizer={})]:
            item = dict(prototype=OWNER,matchKind='exact',modelId=ID)
            self.assertFalse(resolve_scene_pose(item,self.model,self.stock,change,str))
            self.assertIsNone(item['modelId'])
