"""Loose pills can have authored art or receive the default pill type."""
import unittest

from author_map_pillstock import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class PillStockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_loose_tablet_layers(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,model in self.models.items():

            rsi,states = OWNERS[owner]
            self.assertEqual(model['sourcePrototypes'],[owner])
            self.assertEqual(set(model['spriteStates']),set(states))
            self.assertEqual(model['referenceState'],states[0])
            for state in states:
                defs = dict(Sprite=dict(sprite=rsi,noRot=False,layers=[dict(state=state)]))
                item = dict(prototype=owner,matchKind='exact',yaw=1.25)
                self.assertTrue(resolve_scene_pose(item,model,defs,{},normalize_tint))
                self.assertEqual(item['spriteState'],state)
