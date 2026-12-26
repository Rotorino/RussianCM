# CMU14
import math
import unittest
import numpy as np

from author_map_bartaps import ART, COUNT, FACES, MODEL, OWNERS, PREFIX, assemble, controller_clearance
from build_models import part_bounds
from inventory import load_yaml
from sprite_states import saved_pose


class BarTaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_all_directions_and_contacts(self):
        self.assertEqual(len(self.library),len(OWNERS)*4*COUNT)
        for state,owner in OWNERS.items():
            defaults = dict(Sprite=dict(type='Sprite', sprite=ART, state=state, drawdepth='SmallObjects'))
            for i,face in enumerate(FACES):
                uid = PREFIX+state.title()+face+'0'
                model = self.library[uid]
                self.assertEqual(saved_pose(model,defaults,{'Transform':{}},str),(state,None))
                self.assertIsNone(saved_pose(model,defaults,{'Sprite':{'state':'other'}},str)[0])
                item = dict(id=1,prototype=owner,modelId=uid,matchKind='exact',spriteState=state,sourceDirection=i)
                variants = {}
                assemble([item],self.library,variants,{1:dict(components=dict(Transform={}))})
                parts = variants[item['geometryKey']]
                low,high = np.array([part_bounds(p) for p in parts]).transpose(1,0,2)
                self.assertEqual(low[:,2].min(),0)
                delta = np.minimum(high[:,None],high)-np.maximum(low[:,None],low)
                self.assertFalse(np.triu((delta>1e-5).all(2),1).any())
                touch = (delta>=-1e-5).all(2) & ((delta>1e-5).sum(2)>=2)
                reached = touch[0]
                while not np.array_equal(reached,wider := touch[reached].any(0)):
                    reached = wider
                self.assertTrue(reached.all())
                assemble([item],{uid:model},variants,{})
                self.assertIsNone(item['modelId'])

    def test_same_grid_controller(self):
        item = dict(id=33511,sourceDirection=3,renderYaw=0,position=[44.5,-71.5,0])
        peer = dict(id=520,matchKind='exact',modelId='CMU3DWallAPC',position=item['position'],yaw=math.pi/2)
        records = {i:dict(components=dict(Transform=dict(parent=1))) for i in (33511,520)}
        self.assertEqual(controller_clearance(item,[peer],records),-.10325)
        peer['yaw'] = 0
        self.assertEqual(controller_clearance(item,[peer],records),0)
        peer['yaw'] = math.pi/2
        records[520]['components']['Transform']['parent'] = 2
        self.assertEqual(controller_clearance(item,[peer],records),0)
