# CMU14 - saved fixture artwork and contact validation.
"""Stock packed and deployed dummy art, and shared desk allocation order."""
import unittest
import numpy as np
from author_map_cprdummy import Sources, ART, STATES, geometry
from sheet_pile_placement import place_training_sets


class CPRDummyTest(unittest.TestCase):
    def test_training_mold(self):
        source = Sources()
        for i,state in enumerate(STATES):
            image = source.frame(ART,state)
            expected = np.array(image)
            expected[expected[:,:,3]==0] = 0
            actual = np.zeros_like(expected)
            for p in geometry(image,i == 1):
                x,y,z = p['min']
                u,v,w = p['max']
                self.assertTrue(x<u and y<v and z==0 and w>0)
                actual[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)] = [
                    *bytes.fromhex(p['color'][1:]),255]
            np.testing.assert_array_equal(actual,expected)

    def test_source_order_and_separate_grids(self):
        source = Sources()
        name = 'CMU3DMapCPRDummy'
        poses = [list(geometry(source.frame(ART,state),i == 1)) for i,state in enumerate(STATES)]
        records = {u:dict(prototype='RMCCPRDummy',components={'Transform':{'parent':2 if u==3 else 1}})
                   for u in [5,7,1,3,9]}
        rows = [dict(modelId=name,matchKind='exact',position=[.5,.5,0],yaw=0,id=u,
                     geometryKey='deployed' if u==9 else 'packed',renderOffset=[0,0,.862]) for u in reversed(records)]
        place_training_sets(rows,{name:{'parts':poses[0]}},{'deployed':poses[1]},records)
        self.assertEqual({r['id']:r['renderOffset'][2] for r in rows},
                         {5:.862,7:1.006,1:1.15,3:.862,9:.862})
