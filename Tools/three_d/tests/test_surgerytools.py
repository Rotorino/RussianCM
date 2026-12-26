"""Stock medical instruments keep their saved rotation and reject alternate artwork."""
import unittest

from author_map_surgerytools import MODEL, OWNERS, ROOT
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class SurgicalToolsTest(unittest.TestCase):
    def test_stock_dropped_state(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 12)
        self.assertEqual({m['referencePrototype'] for m in models},set(OWNERS))
        for model in models:
            owner = model['referencePrototype']
            with self.subTest(owner=owner):
                rsi, state = OWNERS[owner]
                sprite = dict(sprite=ROOT+rsi,noRot=False,state=state,drawdepth='Items')
                e = dict(prototype=owner,matchKind='exact',yaw=.6)
                self.assertTrue(resolve_scene_pose(e,model,dict(Sprite=sprite),{},normalize_tint))
                self.assertEqual(e['spriteState'],state)
                self.assertTrue(model['useEntityRotation'])
                for override in (dict(state='other'),dict(noRot=True),dict(offset='.1,0')):
                    self.assertIsNone(saved_pose(model,dict(Sprite=sprite),dict(Sprite=override),normalize_tint)[0])
                translucent = [p for p in model['parts'] if p.get('singleSided')]
                self.assertEqual(len(translucent),int(state=='predator_drill'))
                for part in translucent:
                    self.assertEqual(part['color'],'#FFFFFF2B')
