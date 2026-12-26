# CMU14
import unittest

from author_map_portable_generators import MODEL as WHEELED
from author_map_skidgens import MODEL, OWNER, RSI
from inventory import load_yaml
from sprite_states import saved_pose


class SkidGeneratorTest(unittest.TestCase):
    def test_basic(self):
        model, = load_yaml(MODEL.read_bytes())
        self.assertEqual(model['sourcePrototypes'], [OWNER])
        sprite = dict(sprite=RSI, snapCardinals=True, state='generator')
        self.assertEqual(saved_pose(model, dict(Sprite=sprite), {}, str), ('generator',None))
        for change in [dict(snapCardinals=False), dict(state='broken'), dict(offset='0,1')]:
            self.assertIsNone(saved_pose(model, dict(Sprite={**sprite,**change}), {}, str)[0])
        self.assertTrue(any(p.get('pitch') for p in model['parts']))

    def test_orochi(self):
        models = load_yaml(WHEELED.read_bytes())
        model, = (m for m in models if 'CMUGeneratorPortableOrochi' in m['sourcePrototypes'])
        self.assertEqual(model['sourcePrototypes'], ['RMCPortableGenerator2','CMUGeneratorPortableOrochi'])
        sprite = dict(sprite='_RMC14/Structures/Power/generators.rsi', noRot=True, state='portgen1')
        self.assertEqual(saved_pose(model, dict(Sprite=sprite), {}, str), ('portgen1',None))
        sprite['state'] = 'portgen0'
        self.assertIsNone(saved_pose(model, dict(Sprite=sprite), {}, str)[0])
