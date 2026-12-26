# CMU14 - saved fixture artwork and contact validation.
"""Loose tie variants and stock burn-state fallback."""
import unittest
from author_map_smallgoods import MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose, resolve_scene_pose


class LooseGoodsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library={p:m for m in load_yaml(MODEL.read_bytes()) for p in m['sourcePrototypes']}

    def test_burn_visual_ownership(self):
        for owner in ('Cigarette','SoakedCigarette'):
            model=self.library[owner]
            defaults=dict(Sprite=dict(sprite=model['referenceRsi'],state='unlit-icon'), Smokable={})
            self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('unlit-icon',None))
            for state in ('Lit','Burnt'):
                saved=dict(Smokable=dict(state=state))
                self.assertIsNone(saved_pose(model,defaults,saved,normalize_tint)[0])
                item=dict(prototype=owner,matchKind='exact',yaw=0)
                self.assertFalse(resolve_scene_pose(item,model,defaults,saved,normalize_tint))

    def test_tie_variants(self):
        for owner,state in [('RMCZipties','cuff'),('ZiptiesBroken','cuff-broken')]:
            model=self.library[owner]
            defaults=dict(Sprite=dict(sprite=model['referenceRsi'],state=state))
            self.assertEqual(saved_pose(model,defaults,{},normalize_tint),(state,None))
            self.assertIsNone(saved_pose(model,defaults,dict(Sprite=dict(state='unknown')),normalize_tint)[0])
