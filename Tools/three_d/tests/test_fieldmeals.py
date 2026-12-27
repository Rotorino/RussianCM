# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_fieldmeals import CLOTHING, MODEL, Sources
from inventory import load_yaml
from placement import vector


class FieldMealsTest(unittest.TestCase):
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

    def test_soft_packet_follows_planks_and_clears_narrow_supports(self):
        from headwear_placement import choose
        packet = [(-.2, -.2, 0, .2, .86, .93), (0, -.2, .2, .2, .86, .93)]
        table = ('CMU3DPoorWoodTable', [(-.8, -.8, .8, .8, .79, .86),
                                      (-.11, -.4, -.09, .4, .861, .865)])
        self.assertEqual(choose(packet, [table], .86, pouch=True), (0, 0, .862, [.005, 0]))
        for model in ('CMU3DWeyaWaterBottle', 'CMU3DBeerLiteCan', 'CMU3DRMCFork'):
            obstacle = (model, [(-.06, -.06, .06, .06, .862, 1.1)])
            dx, dy, z, _ = choose(packet, [table, obstacle], .86, pouch=True)
            self.assertGreaterEqual(max(abs(dx), abs(dy)), .26)
            self.assertEqual(z, .862)
            self.assertEqual(choose(packet, [table, obstacle], .86, flat=True)[2], 1.102)
