"""The three wreck finishes use complete assemblies with same-grid supports."""
import math
import unittest

from author_map_loaderwrecks import ART, MODEL, PREFIX, STATES
from inventory import load_yaml
from loader_wrecks import fit_wrecks


class LoaderWreckTest(unittest.TestCase):
    def setUp(self):
        self.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}
        self.item = dict(id=1,prototype='RMCMechPowerLoaderWreckageBlue',position=[0,0,0],
                         modelId=PREFIX+'BlueFrame',matchKind='exact')
        self.records = {i:dict(components=dict(Transform=dict(parent=1))) for i in (1,2,3)}
        self.defaults = {self.item['prototype']:dict(Sprite=dict(noRot=True,sprite=ART,layers=[dict(state='wreck_ft')]))}

    def test_opposed_rails(self):
        peers = [dict(id=i,modelId='CMU3DPlatformEdge',matchKind='exact',position=[0,0,0],yaw=a)
                 for i,a in [(2,math.pi/2),(3,-math.pi/2)]]
        for parent in (2,1):
            self.records[3]['components']['Transform']['parent'] = parent
            item = self.item.copy()
            variants = {}
            fit_wrecks([item,*peers],self.library,variants,self.records,self.defaults)
            self.assertEqual(item['renderOffset'][2],.392 if parent==1 else 0.)
            self.assertEqual(len(variants[item['geometryKey']]),sum(len(m['parts']) for m in self.library.values()
                                                                    if m['referenceState']=='wreck_ft'))

    def test_hybrisa_lid(self):
        lid = dict(id=2,modelId='CMU3DMapRMCCrateMini',matchKind='exact',position=[-.19768,-.18667,0])
        wall = dict(id=3,modelId='CMU3DHybrisaSpacePortReinforcedStructuralWall',matchKind='exact',
                    position=[.03879,.615347,0])
        self.library[lid['modelId']] = dict(parts=[dict(max=[.25,.25,.378])])
        fit_wrecks([self.item,lid,wall],self.library,{},self.records,self.defaults)
        self.assertEqual(self.item['support']['entity'],2)
        for x,target in zip(self.item['renderOffset'],(-.07768,-.387653,.3785)):
            self.assertAlmostEqual(x,target)

    def test_mismatched_paint(self):
        self.defaults[self.item['prototype']]['Sprite']['layers'][0]['state'] = 'wreck'
        fit_wrecks([self.item],self.library,{},self.records,self.defaults)
        self.assertIsNone(self.item['modelId'])
