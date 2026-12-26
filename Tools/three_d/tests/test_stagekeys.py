# CMU14
"""Verify source views, directional selection and carpet placement of floor keyboards."""
import unittest

from author_map_stagekeys import ART, KEYS, MODEL
from inventory import load_yaml
from sprite_states import resolve_scene_pose


class KeyboardTest(unittest.TestCase):
    def test_four_views(self):
        models = {m['id']:m for m in load_yaml(MODEL.read_bytes())}
        self.assertEqual(len(models),12)
        for owner,state,height in KEYS:
            root = next(m for m in models.values() if m['sourcePrototypes']==[owner])
            self.assertEqual(len(set(root['directionalModels'])),4)
            for i,key in enumerate(root['directionalModels']):
                model = models[key]
                self.assertEqual(model['referenceDirection'],i)
                self.assertEqual(model['referenceState'],state)
                self.assertEqual(model['referencePrototype'],owner)
                self.assertLessEqual(len(model['parts']),128)
                self.assertTrue(model['sourceSpriteRotates'] and model['useEntityRotation'])

    def test_rotating_stock_layer(self):
        for model in load_yaml(MODEL.read_bytes()):
            state = model['referenceState']
            sprite = dict(type='Sprite',sprite=ART,state=state)
            item = dict(modelId=model['id'],prototype=model['referencePrototype'],matchKind='exact',
                        sourceDirection=model['referenceDirection'])
            self.assertTrue(resolve_scene_pose(item,model,dict(Sprite=sprite),dict(Transform={}),str))
            self.assertEqual(item['spriteState'],state)
            for edit in [dict(visible=False),dict(offset='0.25,0'),dict(state='daw-base')]:
                self.assertFalse(resolve_scene_pose(dict(item),model,dict(Sprite={**sprite,**edit}),{},str))
