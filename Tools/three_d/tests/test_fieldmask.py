# CMU14 - saved fixture artwork and contact validation.
"""Dropped mask relief and source paint."""
import unittest
import numpy as np
from author_map_fieldmask import MASKS, MODEL, Sources
from inventory import load_yaml
from placement import vector


class DroppedMaskTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_top_and_rim(self):
        self.assertEqual(set(MASKS),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),1)
        src=Sources()
        for m in self.entries:
            image=np.asarray(src.frame(m['referenceRsi'],'icon')).copy()
            image[image[:,:,3]==0]=0
            actual=np.zeros_like(image)
            top=np.zeros((32,32))
            self.assertLessEqual(len(m['parts']),128)
            self.assertEqual(m['parts'],m['spriteStates']['icon']['frames'][0]['parts'])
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


    def test_stacked_mask_contacts(self):
        cells = self.entries[0]['parts']
        peak = max(vector(p['max'])[2] for p in cells)
        points = [vector(p['min']) for p in cells if vector(p['max'])[2] == peak]
        for sx in (-1,1):
            for sy in (-1,1):
                self.assertTrue(any((x+1/64)*sx > 0 and (y+2/32)*sy > 0 and z==0 for x,y,z in points))
