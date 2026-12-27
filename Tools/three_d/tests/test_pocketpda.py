# CMU14 - saved fixture artwork and contact validation.
"""Initialized and custom dropped PDA appearances."""
import unittest
from author_map_pocketpda import MODEL, ART
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose, resolve_scene_pose


class PassengerPdaTest(unittest.TestCase):
    def setUp(self):
        self.model,=load_yaml(MODEL.read_bytes())
        self.defaults=dict(Sprite=dict(sprite=ART,layers=[
            dict(state='pda',map=['enum.PdaVisualLayers.Base']),
            dict(state='light_overlay',map=['enum.PdaVisualLayers.Flashlight'],shader='unshaded',visible=False),
            dict(state='id_overlay',map=['enum.PdaVisualLayers.IdLight'],shader='unshaded',visible=False)]),
            Pda=dict(id='PassengerIDCard'),PdaVisuals={},UnpoweredFlashlight=dict(type='UnpoweredFlashlight'))

    def test_id_and_overrides(self):
        self.assertEqual(saved_pose(self.model,self.defaults,{},normalize_tint),('pda',None))
        for key in ('Appearance','ContainerContainer','UnpoweredFlashlight','Pda'):
            self.assertIsNone(saved_pose(self.model,self.defaults,{key:{}},normalize_tint)[0])
        self.defaults['Pda'].clear()
        self.assertIsNone(saved_pose(self.model,self.defaults,{},normalize_tint)[0])

    def test_stock_offset_and_lamp(self):
        saved=dict(Sprite=dict(type='Sprite',offset='0.5625,0.1875'))
        item=dict(prototype='PassengerPDA',matchKind='exact',yaw=0)
        self.assertTrue(resolve_scene_pose(item,self.model,self.defaults,saved,normalize_tint))
        lamp,=[p for p in self.model['parts']if p['label']=='ID lamp']
        self.assertTrue(lamp['unshaded'])
        self.assertEqual(lamp['color'],'#00FF00')
        self.defaults['Sprite']['layers'][1]['visible']=True
        self.assertFalse(resolve_scene_pose(item,self.model,self.defaults,saved,normalize_tint))
