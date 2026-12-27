# CMU14 - saved fixture artwork and contact validation.
"""Dropped cloth covers retain the stock projection after support fitting."""
import unittest
import numpy as np
from author_map_clothcovers import OWNERS, Sources, geometry
from cloth_cover_placement import settle


class CoverTest(unittest.TestCase):
    def test_desk_and_crossing_threads(self):
        source = Sources()
        desk = dict(min=[-.5,-.5,.79], max=[.5,.5,.86])
        edge = dict(min=[-.5,-.1,.86], max=[0,.1,.869])
        for owner, art in OWNERS.items():
            image = source.frame(art,'icon')
            parts = list(geometry(image,'Netting' in owner))
            self.assertLessEqual(len(parts),128)
            landed = settle((0,0,.871,0),parts,[((0,0,0,0),[desk,edge])])
            self.assertTrue(any(p['min'][2]==-.009 for p in landed))
            self.assertTrue(any(p['min'][2]==0 for p in landed))
            for boxes in (parts,landed):
                actual = np.zeros((32,32,4),np.uint8)
                for p in sorted(boxes,key=lambda b:b['max'][2]):
                    x,y,z = p['min']
                    u,v,w = p['max']
                    self.assertGreater(w,z)
                    actual[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)] = [
                        *bytes.fromhex(p['color'][1:]),255]
                np.testing.assert_array_equal(actual,np.asarray(image))

    def test_no_support(self):
        self.assertIsNone(settle((0,0,0,0),[],[]))

    def test_distant_floor_does_not_pull_cloth_off_table(self):
        floor = dict(min=[-1,-1,-.1],max=[1,1,0])
        self.assertIsNone(settle((0,0,.871,0),[],[((0,0,0,0),[floor])]))
