# CMU14
import unittest

import numpy as np

from author_map_deckstands import FAMILIES, MODEL, PREFIX, assemble, frame_parts
from build_models import part_bounds
from inventory import load_yaml
from sprite_states import saved_pose


class DeckStands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_stock_facing_and_sections(self):
        for family, (owner, art, state, count) in FAMILIES.items():
            uid = PREFIX+family+'0'
            model = self.library[uid]
            sprite = dict(type='Sprite',sprite=art,snapCardinals=True,state=state)
            defaults = dict(Sprite=sprite)
            self.assertEqual(saved_pose(model,defaults,{'Transform':{}},str),(state,None))
            for field,value in [('state','broken'),('snapCardinals',False),('offset','0.25,0')]:
                self.assertIsNone(saved_pose(model,defaults,{'Sprite':{field:value}},str)[0])
            e = dict(modelId=uid,prototype=owner,matchKind='exact',spriteState=state)
            variants = {}
            assemble([e],self.library,variants)
            self.assertEqual(variants[e['geometryKey']],frame_parts(self.library,family,0))
            assemble([e],{uid:model},variants)
            self.assertIsNone(e['modelId'])

    def test_pose_contacts_and_cycle(self):
        for family, (owner, art, state, count) in FAMILIES.items():
            delays = [.2]*4 if family=='Chem' else [1]
            for i in range(count):
                model = self.library[PREFIX+family+str(i)]
                self.assertEqual(model['spriteStates'][state]['delays'],delays)
            for frame in range(len(delays)):
                parts = frame_parts(self.library,family,frame)
                low,high = np.array([part_bounds(p) for p in parts]).transpose(1,0,2)
                self.assertAlmostEqual(low[:,2].min(),-.01)
                self.assertAlmostEqual(high[:,2].max(),(29 if family=='Eva' else 31 if frame==3 else 30)/24,places=5)
                delta = np.minimum(high[:,None],high)-np.maximum(low[:,None],low)
                self.assertFalse(np.triu((delta>1e-5).all(2),1).any())
                touch = (delta>=-1e-5).all(2) & ((delta>1e-5).sum(2)>=2)
                reached = touch[0]
                while not np.array_equal(reached, wider := touch[reached].any(0)):
                    reached = wider
                self.assertTrue(reached.all())
            self.assertIsNone(frame_parts(self.library,family,len(delays)))
