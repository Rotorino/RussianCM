"""Intact cargo shell proof."""
import unittest

from author_map_sealedcases import MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose
from wooden_cabinet_states import CRATE_LAYERS


class SealedCasesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_yaml(MODEL.read_bytes())

    def test_only_intact_shells(self):
        self.assertEqual(sum(len(m['sourcePrototypes']) for m in self.models),3)
        for model in self.models:
            layers = [CRATE_LAYERS[0]]
            if model['id']=='CMU3DMapSealedCaseDense':
                layers.extend([CRATE_LAYERS[1],CRATE_LAYERS[3]])
            defaults = dict(Sprite=dict(sprite=model['referenceRsi'],noRot=True,layers=layers),CrateOpenable={})
            self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('base',None))
            for override in [dict(Sprite={}),dict(CrateOpenable={}),dict(PaperLabel={}),dict(EntityStorage={}),dict(Appearance={}),dict(ContainerContainer={})]:
                self.assertIsNone(saved_pose(model,defaults,override,normalize_tint)[0])
            if len(layers)>1:
                layers.pop(1)
                self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])
