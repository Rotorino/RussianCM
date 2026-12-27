# CMU14 - saved fixture artwork and contact validation.
"""Packet source paint and measured rack spacing."""
import unittest
import numpy as np
from author_map_quickgauze import PACKETS, MODEL, Sources
from inventory import load_yaml
from placement import vector


class QuickGauzeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_wrap_and_seams(self):
        self.assertEqual(set(PACKETS),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),1)
        src=Sources()
        for m in self.entries:
            image=np.asarray(src.frame(m['referenceRsi'],'quickclot')).copy()
            image[image[:,:,3]==0]=0
            actual=np.zeros_like(image)
            top=np.zeros((32,32))
            self.assertLessEqual(len(m['parts']),128)
            self.assertEqual(m['parts'],m['spriteStates']['quickclot']['frames'][0]['parts'])
            for part in m['parts']:
                x,y,z=vector(part['min'])
                u,v,w=vector(part['max'])
                span=np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(top[span]==0),m['id'])
                self.assertGreaterEqual(z,0)
                self.assertGreater(w,z)
                top[span]=w
                actual[span]=list(bytes.fromhex(part['color'][1:]))
            np.testing.assert_array_equal(image,actual)



    def test_removal_and_grid(self):
        from gauze_racks import PACKET, BAND, RACK, GROUPS, settle_packets
        for group in GROUPS:
            for mask in range(1<<len(group)):
                items=[dict(id=0, modelId=RACK, position=[1,2,0], yaw=0, matchKind='exact')]
                for i,(model,x,y,_,_,_) in enumerate(group):
                    if mask & (1<<i):
                        items.append(dict(id=i+1, modelId=model, position=[1+x,2+y,0], yaw=0, matchKind='exact'))
                records={item['id']:dict(components=dict(Transform=dict(parent=9))) for item in items}
                records[0]['components']['Transform']['parent']=10
                settle_packets(items,records)
                self.assertTrue(all('renderOffset' not in e for e in items))
                records[0]['components']['Transform']['parent']=9
                settle_packets(items,records)
                layers=0
                for e in items[1:]:
                    slot=e['id']-1
                    if e['modelId']==BAND and not mask & (1<<group[slot][-1]):
                        self.assertNotIn('renderOffset',e)
                        continue
                    expect=layers if group==GROUPS[0] else int(e['modelId']==BAND)
                    self.assertAlmostEqual(e['renderOffset'][2],.95+.055*expect)
                    layers+=1
