# CMU14
"""The stack lifter shares the client's exercise clock and fixed frame."""
import json
import unittest

import numpy as np

from author_map_liftstack import ACTIVE, FITNESS, ID, MODEL, OVERLAY, OWNER, REST
from build_models import part_bounds
from inventory import load_yaml
from sprite_states import lifter_parts, resolve_scene_pose, scene_variants


class StackLifterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, = load_yaml(MODEL.read_bytes())

    def test_saved_switch(self):
        slot = 'enum.CMUExerciseMachineVisuals.InUse'
        states = {False:dict(state=REST), True:dict(state=ACTIVE)}
        source = dict(Sprite=dict(type='Sprite',sprite=FITNESS,noRot=True,layers=[dict(state=REST,map=[slot])]),
                      GenericVisualizer=dict(visuals={slot:{slot:states}}),
                      CMUExerciseMachine=dict(exercise='StackLifter'))
        for defaults in [source,json.loads(json.dumps(source))]:
            item = dict(prototype=OWNER,modelId=ID,matchKind='exact')
            self.assertTrue(resolve_scene_pose(item,self.model,defaults,dict(Transform={}),str))
            self.assertEqual(item['spriteState'], REST)
            variants = {}
            scene_variants([item], {ID:self.model}, variants)
            self.assertEqual(variants[item['geometryKey']],lifter_parts(self.model,REST,0))
            for saved in [dict(Appearance={}),dict(Sprite=dict(offset='1,0')),dict(CMUExerciseMachine={})]:
                self.assertFalse(resolve_scene_pose(dict(item),self.model,defaults,saved,str))
        states[True] = dict(state='other')
        self.assertFalse(resolve_scene_pose(dict(item),self.model,source,{},str))

    def test_rack_carries_all_poses(self):
        states = self.model['spriteStates']
        self.assertEqual(set(states), {REST,OVERLAY,ACTIVE})
        self.assertEqual(states[ACTIVE]['delays'], [.2]*4)
        for state in states.values():
            self.assertTrue(all(0 < len(f['parts']) <= 128 for f in state['frames']))
        for name,i in [(REST,0),*((ACTIVE,k) for k in range(4))]:
            with self.subTest(name=name,frame=i):
                parts = lifter_parts(self.model,name,i)
                low,high = np.array([part_bounds(p) for p in parts]).transpose(1,0,2)
                overlap = np.minimum(high[:,None],high)-np.maximum(low[:,None],low)
                touches = (overlap >= -1e-6).all(2) & ((overlap > 1e-6).sum(2) >= 2)
                supported = low[:,2] == 0
                while True:
                    before = supported.sum()
                    supported |= touches[supported].any(0)
                    if before == supported.sum():
                        break
                self.assertTrue(supported.all())
