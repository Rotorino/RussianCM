# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_synthkeys import KEYS, MODEL, key_image, Sources
from inventory import load_yaml
from placement import vector


class SyntheticKeysTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_base_and_lit_composite(self):
        self.assertEqual(set(KEYS),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),len(KEYS))
        src=Sources()
        for m in self.entries:
            self.assertEqual(m['parts'], m['spriteStates'][m['referenceState']]['frames'][0]['parts'])
            for state, pose in m['spriteStates'].items():
                self.check_face(src, m, state, pose['frames'][0]['parts'])

    def check_face(self, src, m, state, parts):
        image=np.asarray(key_image(src, m['referenceRsi'],state)).copy()
        image[image[:,:,3]==0]=0
        actual=np.zeros_like(image)
        top=np.zeros((32,32))
        self.assertLessEqual(len(parts),128)
        for part in parts:
            x,y,z=vector(part['min'])
            u,v,w=vector(part['max'])
            span=np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
            self.assertTrue(np.allclose(top[span],z,atol=.000001),m['id'])
            self.assertGreaterEqual(z,0)
            self.assertGreater(w,z)
            top[span]=w
            actual[span]=list(bytes.fromhex(part['color'][1:].ljust(8,'F')))
        np.testing.assert_array_equal(image,actual)



        self.assertEqual(m['sourcePrototypes'],[m['referencePrototype']])
        self.assertTrue(m['useEntityRotation'])
        self.assertFalse(any('surface' in p for p in parts))

    def test_visualizer_and_overrides(self):
        from scene import normalize_tint
        from sprite_states import saved_pose
        layer = 'enum.ToggleableVisuals.Layer'
        for m in self.entries:
            state = m['referenceState']
            marker = {'state':state+'_on', 'visible':False, 'map':[layer]}
            defaults = {'Sprite':{'sprite':m['referenceRsi'], 'layers':[{'state':state},marker]},
                        'ItemToggle':{}, 'GenericVisualizer':{'visuals':{'enum.ToggleableVisuals.Enabled':
                            {layer:{'true':{'visible':True}, 'false':{'visible':False}}}}}}
            self.assertEqual(saved_pose(m, defaults, {}, normalize_tint), (state,None))
            self.assertEqual(saved_pose(m, defaults, {'ItemToggle':{'activated':True}}, normalize_tint),
                             (state+'_on',None))
            for override in ({'Sprite':{'layers':[]}}, {'ItemToggle':{'activated':1}}, {'Appearance':{}}):
                self.assertIsNone(saved_pose(m, defaults, override, normalize_tint)[0])
            marker['visible'] = True
            self.assertIsNone(saved_pose(m, defaults, {}, normalize_tint)[0])

    # CMU14 - reproduce the unquoted switches of the shared defibrillator visualizer.
    def test_yaml_toggle_keys(self):
        from scene import normalize_tint
        from sprite_states import saved_pose
        for model in self.entries:
            state = model['referenceState']
            layer = 'enum.ToggleableVisuals.Layer'
            visuals = load_yaml(b'''enum.ToggleableVisuals.Enabled:
  enum.ToggleableVisuals.Layer:
    True: {visible: true}
    False: {visible: false}
''')
            switches = visuals['enum.ToggleableVisuals.Enabled'][layer]
            self.assertTrue(all(type(key) is bool for key in switches))
            defaults = {'Sprite': {'sprite': model['referenceRsi'], 'layers': [
                {'state':state}, {'state':state+'_on', 'visible':False, 'map':[layer]}]},
                'ItemToggle':{}, 'GenericVisualizer':{'visuals':visuals}}
            for on in (False, True):
                self.assertEqual(saved_pose(model, defaults, {'ItemToggle':{'activated':on}}, normalize_tint),
                                 (state + ('_on' if on else ''), None))
            switches[False]['visible'] = True
            self.assertIsNone(saved_pose(model, defaults, {}, normalize_tint)[0])

    def test_bridge_same_height_surfaces(self):
        from headwear_placement import choose
        device = [(-.25,-.25,.25,.25,.862,.953)]
        left = (-.15,-.25,-.12,.25,.86,.865)
        right = (.12,-.25,.15,.25,.86,.865)
        self.assertEqual(choose(device,[('Table',[left,right])],.862,flat=True,device=True),
                         (0,0,.867,[0]))
        self.assertIsNone(choose(device,[('Table',[left,(*right[:-1],.86)])],.862,flat=True,device=True))
