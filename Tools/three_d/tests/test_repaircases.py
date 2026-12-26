# CMU14 - saved fixture artwork and contact validation.
"""Closed storage, open lid and removal of neighboring tool cases."""
import itertools
import math
import unittest

import numpy as np

from author_map_repaircases import CASES, MODEL, Sources
from headwear_placement import apply
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class WorkshopCasesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = load_yaml(MODEL.read_bytes())

    def test_original_art_and_hinge(self):
        source = Sources()
        self.assertEqual({m['referencePrototype'] for m in self.entries}, set(CASES))
        for m in self.entries:
            self.assertEqual(m['sourcePrototypes'], [m['referencePrototype']])
            self.assertEqual(m['parts'], m['spriteStates']['icon']['frames'][0]['parts'])
            self.assertEqual(set(m['spriteStates']), {'icon','icon-open'})
            for state, pose in m['spriteStates'].items():
                image = np.asarray(source.frame(m['referenceRsi'], state)).copy()
                image[image[:,:,3] == 0] = 0
                actual = np.zeros_like(image)
                heights = np.zeros((32,32))
                parts = pose['frames'][0]['parts']
                self.assertLessEqual(len(parts),128)
                for p in parts:
                    x,y,z = vector(p['min'])
                    u,v,w = vector(p['max'])
                    self.assertGreater(w,z)
                    self.assertNotIn('surface',p)
                    if p['label']=='Base foot':
                        self.assertEqual((z,w),(0,.01))
                        continue
                    span = np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                    self.assertTrue(np.all(heights[span]==0))
                    heights[span] = w
                    actual[span] = list(bytes.fromhex(p['color'][1:].ljust(8,'F')))
                np.testing.assert_array_equal(image,actual)
                if state == 'icon-open':
                    self.assertTrue(np.all(np.diff(heights[4:12,16])<0))
                    self.assertGreater(heights[12,16],heights[15,16])

    def test_closed_ui_and_layer_ownership(self):
        for m in self.entries:
            defaults = {
                'Sprite': {'sprite':m['referenceRsi'],'state':'icon','layers':[{'state':'icon','map':['base']}]},
                'Storage':{}, 'Appearance':{},
                'GenericVisualizer':{'visuals':{'enum.StorageVisuals.Open':{'base':{
                    'true':{'state':'icon-open'},'false':{'state':'icon'}}}}}
            }
            self.assertEqual(saved_pose(m,defaults,{},normalize_tint),('icon',None))
            for override in ('Sprite','UserInterface','Appearance','GenericVisualizer'):
                self.assertIsNone(saved_pose(m,defaults,{override:{}},normalize_tint)[0])
            defaults['Sprite']['layers'][0]['state']='icon-open'
            self.assertIsNone(saved_pose(m,defaults,{},normalize_tint)[0])

    # CMU14 - exercise unquoted source switches and reject changed appearances.
    def test_yaml_storage_switch(self):
        for m in self.entries:
            visual = load_yaml(b'''enum.StorageVisuals.Open:
  base:
    true: {state: icon-open}
    false: {state: icon}
''')
            keys = visual['enum.StorageVisuals.Open']['base']
            self.assertTrue(all(type(k) is bool for k in keys))
            defaults = {
                'Sprite': {'sprite': m['referenceRsi'], 'state': 'icon', 'layers': [{'state':'icon', 'map':['base']}]},
                'Storage': {}, 'Appearance': {}, 'GenericVisualizer': {'visuals': visual}}
            self.assertEqual(saved_pose(m, defaults, {}, normalize_tint), ('icon', None))
            self.assertIsNone(saved_pose(m, defaults, {'Storage':{}}, normalize_tint)[0])
            keys[False]['state'] = 'icon-open'
            self.assertIsNone(saved_pose(m, defaults, {}, normalize_tint)[0])
            visual['enum.StorageVisuals.Open']['base'] = {1:{'state':'icon-open'}, 0:{'state':'icon'}}
            self.assertIsNone(saved_pose(m, defaults, {}, normalize_tint)[0])

    def test_toolbox_pickup_combinations(self):
        layout = [
            ('CMU3DMapTravelKitRMCToolboxEmergency', -.339386,-.190025,-.195,-.274),
            ('CMU3DUtilityRMCToolboxElectricalCloud', -.35501,.247475,-.195,.18),
            ('CMU3DUtilityRMCToolboxMechanicalCloud', .13934,.018105,.42,-.178),
            ('CMU3DGreenMechanicalToolbox', .10809,.25248,.42,.18),
        ]
        for count in range(1,5):
            for subset in itertools.combinations(layout,count):
                actors = [dict(id=1,modelId='CMU3DSoroPrisonTable',position=[57.5,68.5,0],yaw=math.pi,matchKind='exact')]
                for n,(model,x,y,_,_) in enumerate(subset,2):
                    actors.append(dict(id=n,modelId=model,position=[57.5+x,68.5+y,0],yaw=-2*math.pi,matchKind='exact'))
                records = {v['id']:{'components':{'Transform':{'parent':2}},'prototype':v['modelId']} for v in actors}
                apply(actors,{}, {},records,{})
                for v,(_,x,y,a,b) in zip(actors[1:],subset):
                    self.assertEqual(v['support']['entity'],1)
                    np.testing.assert_allclose(v['renderOffset'],[a-x,b-y,.862],atol=1e-6)
                    self.assertEqual(v['position'],[57.5+x,68.5+y,0])
