import unittest

from author_map_ventunits import OWNER, PREFIX, STATE, models
from vent_unit_states import assemble, seat


class VentUnitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib={m['id']:m for m in models()}

    def machine(self):
        return dict(id=1,modelId=PREFIX+'0',prototype=OWNER,position=[2,3,0],matchKind='exact',spriteState=STATE)

    def test_synchronized(self):
        for state,delays in ((STATE,[1.5]*4),(STATE+'_off',[1])):
            e=self.machine()
            e['spriteState']=state
            variants={}
            assemble([e],self.lib,variants)
            self.assertGreater(len(variants[e['geometryKey']]),400)
            for m in self.lib.values():
                self.assertEqual(m['spriteStates'][state]['delays'],delays)
                for frame in m['spriteStates'][state]['frames']:
                    self.assertLessEqual(len(frame['parts']),128)
                    self.assertEqual(min(p['min'][2] for p in frame['parts']),-.01)

    def test_unknown_or_incomplete(self):
        for state in (STATE,'unrecognized'):
            e=self.machine()
            e['spriteState']=state
            lib=dict(self.lib)
            if state==STATE:
                lib.pop(PREFIX+'7')
            assemble([e],lib,{})
            self.assertIsNone(e['modelId'])

    def test_grate_contacts(self):
        for x,parent,visible,expected in ((2,1,True,.045),(3,1,True,.045),(4,1,True,0),
                                          (2,2,True,0),(2,1,False,0)):
            e=self.machine()
            peer=dict(id=2,prototype='RMCCatwalkHybrisaElevator',matchKind='exact',
                      modelId='CMU3DHybrisaElevatorGrate',position=[x,3,0])
            records={1:dict(components=dict(Transform=dict(parent=1))),
                     2:dict(components=dict(Transform=dict(parent=parent),Sprite=dict(visible=visible)))}
            seat([e,peer],records)
            self.assertEqual(e.get('renderOffset',[0,0,0])[2],expected)
