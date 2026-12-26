"""All jukebox parts use the same stock frame and reject unsupported saved layers."""
import unittest
import numpy as np

from author_map_musicboxes import ART, BANDS, MODEL, OWNER, PREFIX
from author_redux_coverage import Sources
from inventory import load_yaml
from layout import vector
from music_box_states import assemble, saved_state


class JukeboxTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models={m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def setUp(self):
        self.item=dict(prototype=OWNER,modelId=PREFIX+'Selector',matchKind='exact')
        self.owner=dict(Sprite=dict(type='Sprite',sprite=ART,layers=[dict(state='off',map=['enum.JukeboxVisualLayers.Base'])]),
                        Jukebox=dict(offState='off',onState='on',selectState='select'))
        self.record=dict(components=dict(Transform={},RMCPowerReceiver=dict(type='RMCPowerReceiver')))

    def test_stock_frames(self):
        src=Sources()
        for state in ('off','on','select'):
            count=7 if state=='select' else 1
            for i in range(count):
                pixels=np.array(src.frame(ART,state,0,i))
                actual=np.zeros_like(pixels)
                for label in BANDS:
                    pose=self.models[PREFIX+label]['spriteStates'][state]
                    self.assertEqual(len(pose['frames']),count)
                    if state=='select':
                        self.assertEqual(pose['delays'],[.1]*7)
                    for p in pose['frames'][i]['parts']:
                        x,y,z=vector(p['min'])
                        X,Y,Z=vector(p['max'])
                        self.assertLess(y,0)
                        self.assertGreater(Y,0)
                        face=actual[round(32-32*Z):round(32-32*z),round(16+32*x):round(16+32*X)]
                        self.assertFalse(face[:,:,3].any())
                        face[:]=[*bytes.fromhex(p['color'][1:]),255]
                pixels[pixels[:,:,3]==0]=0
                self.assertTrue(np.array_equal(actual,pixels))

    def test_raw_power_receiver(self):
        for power in (True,False):
            if not power:
                del self.record['components']['RMCPowerReceiver']
            self.assertTrue(saved_state(self.item,self.models[self.item['modelId']],self.owner,self.record,self.models))
            variants={}
            assemble([self.item],self.models,variants)
            self.assertEqual(self.item['spriteState'],'off')
            self.assertEqual(len(variants[self.item['geometryKey']]),sum(len(m['parts'])for m in self.models.values()))

    def test_unknown_state_and_missing_band(self):
        model=self.models[self.item['modelId']]
        library=self.models.copy()
        del library[PREFIX+'Crown']
        self.assertFalse(saved_state(self.item.copy(),model,self.owner,self.record,library))
        for name in ('Appearance','Sprite','Jukebox'):
            self.record['components'][name]={}
            self.assertFalse(saved_state(self.item.copy(),model,self.owner,self.record,self.models))
            del self.record['components'][name]
