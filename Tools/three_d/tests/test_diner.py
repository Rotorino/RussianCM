"""Original food and litter layers, including the three ignored saved Sprite offsets."""
import unittest

from author_map_diner import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class DinerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_visible_food_art(self):
        self.assertEqual(set(self.models), set(OWNERS))
        for owner,(rsi,states) in OWNERS.items():
            sprite = dict(sprite=rsi, drawdepth='Items', noRot=False)
            if owner.startswith('FoodPizza'):
                sprite['layers'] = [dict(state=states[0])]
            else:
                sprite['state'] = states[0]
            entity = dict(prototype=owner, matchKind='exact', yaw=.33)
            self.assertTrue(resolve_scene_pose(entity, self.models[owner], dict(Sprite=sprite), {}, normalize_tint), owner)
            self.assertEqual(entity['spriteState'], states[0])

    def test_client_wrapper_pivot(self):
        for owner,offset in [('FoodPacketMRETrash','-0.34375,0.5'), ('FoodPacketMRETrash','0.40625,-0.03125'),
                             ('FoodPacketSyndiTrash','-0.15625,0.53125')]:
            rsi,states = OWNERS[owner]
            sprite = dict(sprite=rsi, state=states[0], drawdepth='Items', noRot=False)
            entity = dict(prototype=owner, matchKind='exact', yaw=.33)
            override = dict(Sprite=dict(type='Sprite', offset=offset))
            self.assertTrue(resolve_scene_pose(entity, self.models[owner], dict(Sprite=sprite), override, normalize_tint))
            self.assertIsNone(entity.get('materialOffset'))
            override['Sprite']['scale'] = '2,2'
            self.assertFalse(resolve_scene_pose(entity, self.models[owner], dict(Sprite=sprite), override, normalize_tint))
