# CMU14 - saved fixture artwork and contact validation.
"""Alien bed source and underframe clearances."""
import unittest

import numpy as np
from author_map_alienbed import Sources, ART, STATE, geometry


class AlienBedTest(unittest.TestCase):
    def test_weave_and_floor_contacts(self):
        image = Sources().frame(ART, STATE)
        expected = np.array(image)
        expected[expected[:,:,3]==0] = 0
        top = np.zeros_like(expected)
        parts = list(geometry(image))
        self.assertLessEqual(len(parts),128)
        self.assertEqual(sum(p['min'][2]==0 for p in parts),4)
        for p in sorted(parts,key=lambda p:p['max'][2]):
            x,y,z = p['min']
            u,v,w = p['max']
            self.assertTrue(x<u and y<v and z<w)
            if z:
                self.assertGreater(z,.325)
            top[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)] = [
                *bytes.fromhex(p['color'][1:]),255]
        np.testing.assert_array_equal(top,expected)
        self.assertEqual(int((top[:,:,3]>0).sum()),627)
