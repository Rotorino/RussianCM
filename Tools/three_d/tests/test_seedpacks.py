"""Only source-default, unlabelled packet layers have fixed geometry."""
import unittest

from author_map_seedpacks import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class SeedPacketTest(unittest.TestCase):
    def test_labels_and_appearance(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 13)
        self.assertEqual({m['referencePrototype'] for m in models},set(OWNERS))
        for model in models:
            owner = model['referencePrototype']
            with self.subTest(owner=owner):
                label = dict(state='paper',visible=False,map=['enum.PaperLabelVisuals.Layer'],
                             sprite='Objects/Specific/Hydroponics/seeds.rsi')
                base = dict(state='seed')
                sprite = dict(sprite=OWNERS[owner],noRot=False,layers=[base,label])
                defaults = dict(Sprite=sprite,PaperLabel={})
                self.assertEqual(saved_pose(model,defaults,dict(Transform={}),normalize_tint),('seed',None))
                for saved in [dict(Sprite=dict(layers=[base,dict(label,visible=True)])),
                              dict(ContainerContainer={}),dict(Appearance=dict(data={'HasLabel':True})),
                              dict(PaperLabel={}),dict(Sprite=dict(offset='0.1,0'))]:
                    self.assertIsNone(saved_pose(model,defaults,saved,normalize_tint)[0])
