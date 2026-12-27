# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_flairpins import CLOTHING, MODEL, Sources
from inventory import load_yaml
from placement import vector


class FlairPinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_top_and_seams(self):
        self.assertEqual(set(CLOTHING),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),len(CLOTHING))
        src=Sources()
        for m in self.entries:
            image=np.asarray(src.frame(m['referenceRsi'],m['referenceState'])).copy()
            image[image[:,:,3]==0]=0
            actual=np.zeros_like(image)
            top=np.zeros((32,32))
            self.assertLessEqual(len(m['parts']),128)
            self.assertEqual(m['parts'],m['spriteStates'][m['referenceState']]['frames'][0]['parts'])
            for part in m['parts']:
                x,y,z=vector(part['min'])
                u,v,w=vector(part['max'])
                span=np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(top[span]==0),m['id'])
                self.assertGreaterEqual(z,0)
                self.assertGreater(w,z)
                top[span]=w
                actual[span]=list(bytes.fromhex(part['color'][1:].ljust(8,'F')))
            np.testing.assert_array_equal(image,actual)



            self.assertEqual(m['sourcePrototypes'],[m['referencePrototype']])
            self.assertTrue(m['useEntityRotation'])
            self.assertFalse(any('surface' in p for p in m['parts']))
