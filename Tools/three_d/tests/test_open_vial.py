"""The vial body alone represents the stock open empty appearance."""
import unittest

from author_map_open_vial import MODEL, RSI
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class OpenVialTest(unittest.TestCase):
    def setUp(self):
        self.model, = load_yaml(MODEL.read_bytes())
        self.instance = dict(prototype='RMCVial',matchKind='exact',yaw=1.2)
        layer = {'enum.OpenableVisuals.Layer':{True:dict(visible=False),False:dict(visible=True)}}
        self.defaults = dict(
            Sprite=dict(sprite=RSI,layers=[dict(state='vial'),
                dict(state='vial1',map=['enum.SolutionContainerLayers.Fill']),
                dict(state='vial-lid',map=['enum.OpenableVisuals.Layer'],visible=False)]),
            GenericVisualizer=dict(visuals={'enum.OpenableVisuals.Opened':layer}),
            Openable=dict(opened=True), Solution=dict(id='beaker',solution=dict(maxVol=30)),
            SolutionContainerVisuals=dict(maxFillLevels=6,fillBaseName='vial'))

    def test_original_open_empty(self):
        self.assertTrue(resolve_scene_pose(self.instance,self.model,self.defaults,{},normalize_tint))
        self.assertEqual(self.instance['spriteState'],'vial')
        self.assertEqual(len(self.defaults['Sprite']['layers']),3)

    def test_cap_liquid_or_override_requires_visualizer(self):
        for saved in (dict(Openable=dict(opened=False)),dict(Solution=dict(solution={'reagents':[]})),
                      dict(Sprite=dict(layers=[])),dict(Appearance={}),dict(GenericVisualizer={})):
            self.assertFalse(resolve_scene_pose(self.instance.copy(),self.model,self.defaults,saved,normalize_tint))
        self.defaults['Openable']['opened'] = False
        self.assertFalse(resolve_scene_pose(self.instance,self.model,self.defaults,{},normalize_tint))

    def test_inherited_vials_are_not_claimed(self):
        self.instance.update(prototype='Other',matchKind='inherited')
        self.assertFalse(resolve_scene_pose(self.instance,self.model,self.defaults,{},normalize_tint))
