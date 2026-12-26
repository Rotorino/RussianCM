"""Stored south-facing processor art and loose equipment on the shared cover."""
import unittest

from author_map_producepress import MODEL, ART, OWNERS
from inventory import load_yaml
from sheet_pile_placement import place_processor_equipment
from sprite_states import saved_pose


class ProduceProcessorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, = load_yaml(MODEL.read_bytes())

    def test_static_composition_and_overrides(self):
        layers = [
            dict(state='icon',map=['enum.LatheVisualLayers.IsRunning']),
            dict(state='unlit',map=['enum.PowerDeviceVisualLayers.Powered'],shader='unshaded'),
            dict(state='inserting',map=['enum.MaterialStorageVisualLayers.Inserting']),
            dict(state='panel',map=['enum.WiresVisualLayers.MaintenancePanel']),
        ]
        default = dict(Sprite=dict(sprite=ART,layers=layers))
        self.assertEqual(self.model['sourcePrototypes'],OWNERS)
        self.assertLessEqual(len(self.model['parts']),128)
        for saved in ({},{'Transform':{'rot':'0 rad'}},{'ContainerContainer':{}}):
            state,reason = saved_pose(self.model,default,saved,str)
            self.assertIsNotNone(state,reason)
        for override in ({'Sprite':{}},{'Transform':{'rot':'1.57 rad'}},{'Appearance':{}}):
            self.assertIsNone(saved_pose(self.model,default,override,str)[0])
        for layer in layers:
            layer['visible']=False
            self.assertIsNone(saved_pose(self.model,default,{},str)[0])
            del layer['visible']

    def test_rod_requires_matching_support(self):
        for parent,x,yaw in [(1,3,0),(2,3,0),(1,3.125,0),(1,3,1.57)]:
            rod = dict(id=48,modelId='CMU3DFishingRodNaturalFinalCloud',matchKind='exact',position=[3,2,0],yaw=yaw)
            host = dict(id=1089,modelId=self.model['id'],matchKind='exact',position=[x,2,0],yaw=0)
            records = {i:dict(components=dict(Transform=dict(parent=g))) for i,g in ((48,1),(1089,parent))}
            place_processor_equipment([rod,host],{self.model['id']:self.model},records)
            if parent==1 and x==3 and yaw==0:
                self.assertEqual(rod['support']['entity'],1089)
                self.assertAlmostEqual(rod['renderOffset'][2],1.356389)
            else:
                self.assertNotIn('renderOffset',rod)

    def test_only_exact_matches_and_never_lower_existing_support(self):
        for match, other, yaw, initial in [('parent','exact',0,0),('exact','parent',0,0),
                                          ('exact','exact',1.57,0),('exact','exact',0,2)]:
            rod = dict(id=1, modelId='CMU3DFishingRodNaturalFinalCloud', matchKind=match,
                       position=[3,2,0], yaw=0, renderOffset=[.1,.2,initial])
            host = dict(id=2, modelId=self.model['id'], matchKind=other, position=[3,2,0], yaw=yaw)
            records = {i:dict(components=dict(Transform=dict(parent=10))) for i in (1,2)}
            place_processor_equipment([rod,host], {self.model['id']:self.model}, records)
            self.assertEqual(rod['renderOffset'], [.1,.2,initial])
            self.assertEqual('support' in rod, initial == 2)
