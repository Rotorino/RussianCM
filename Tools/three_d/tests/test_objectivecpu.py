# CMU14
"""Objective processor layer selection, contact pads and source timing."""
import unittest

from author_map_objectivecpu import OWNER, models
from inventory import load_yaml
from telecom_states import POWER_LAYER, snapshot
import build_models as bm


class ObjectiveCpuTest(unittest.TestCase):
    def test_source_layers(self):
        model, = models()
        self.assertEqual(model['sourcePrototypes'], [OWNER])
        settings = {True:dict(visible=True),False:dict(visible=False)}
        defaults = dict(GenericVisualizer=dict(visuals={'enum.PowerDeviceVisuals.Powered':{POWER_LAYER:settings}}))
        layers = [dict(state='cpu_off'),dict(state='cpu',map=[POWER_LAYER])]
        self.assertEqual(snapshot(model,defaults,{},layers),dict(state='cpu'))
        layers[1]['visible'] = False
        self.assertEqual(snapshot(model,defaults,{},layers),dict(state='cpu_off'))
        self.assertIsNone(snapshot(model,defaults,dict(GenericVisualizer={}),layers))
        self.assertIsNone(snapshot(model,defaults,{},layers[::-1]))

    def test_pads_on_all_frames(self):
        model, = models()
        base, = (entry for entry in load_yaml((bm.WORLD_SOURCE/'cmu_map_ai_equipment.yml').read_bytes())
                 if entry['id']=='CMU3DMapAICPU')
        for key, pose in model['spriteStates'].items():
            source = base['spriteStates'][key]
            self.assertEqual(pose['delays'],source['delays'])
            for frame, original in zip(pose['frames'],source['frames'],strict=True):
                self.assertEqual(frame['parts'][:-4],original['parts'])
                for foot in frame['parts'][-4:]:
                    self.assertEqual((foot['min'][2],foot['max'][2]),(-.01,0))
