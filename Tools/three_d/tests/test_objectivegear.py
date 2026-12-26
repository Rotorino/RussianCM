"""Check dropped objective device states and support planes."""
import unittest

from author_map_objectivegear import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class ObjectiveGearTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_devices_use_their_own_state(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,model in self.models.items():
            rsi,(state,) = OWNERS[owner]
            defs = dict(Sprite=dict(sprite=rsi,noRot=False,state=state))
            item = dict(prototype=owner,matchKind='exact',yaw=1.25)
            self.assertTrue(resolve_scene_pose(item,model,defs,{},normalize_tint))
            self.assertEqual(item['spriteState'],state)

            self.assertTrue(model['useEntityRotation'])
            self.assertEqual(model['sourcePrototypes'],[owner])
            self.assertEqual(model['placement'],'surface')
            self.assertGreaterEqual(len({float(p['max'].split(',')[2]) for p in model['parts']}),4)
            self.assertEqual(min(float(p['min'].split(',')[2]) for p in model['parts']),0)
