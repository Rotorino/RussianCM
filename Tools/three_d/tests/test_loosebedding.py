# CMU14 - saved fixture artwork and contact validation.
"""Folded linen and medical bed appearance and support regressions."""
import unittest
import numpy as np
from author_map_loosebedding import Sources, OWNERS, BED_ART, frame, geometry, medical_bed
from sheet_pile_placement import fit_piles


class LooseBeddingTest(unittest.TestCase):
    def test_weave_and_bed_projection(self):
        source = Sources()
        for state in [*OWNERS.values(),'bed-MED']:
            bed = state == 'bed-MED'
            image = source.frame(BED_ART,state) if bed else frame(source,state)
            parts = list(medical_bed(image) if bed else geometry(image,state))
            self.assertLessEqual(len(parts),128)
            painted = np.zeros((32,32,4),dtype=np.uint8)
            for p in sorted(parts,key=lambda p:p['max'][2]):
                x,y,z = p['min']
                u,v,w = p['max']
                self.assertTrue(x<u and y<v and z<w)
                color = bytes.fromhex(p['color'][1:])
                painted[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)] = list(color[:3])+[color[3] if len(color)==4 else 255]
            expected = np.array(image)
            expected[expected[:,:,3]==0] = 0
            np.testing.assert_array_equal(painted,expected)

    def test_client_only_brown_offset(self):
        lower = 'CMU3DMapLinenBedsheetHOP'
        upper = 'CMU3DBedsheetBrown'
        items = [dict(id=i,prototype=p,modelId=p,position=[.5,.5,0],yaw=0,matchKind='exact',
                      renderOffset=[0,0,.388]) for i,p in [(43648,lower),(43650,upper)]]
        records = {e['id']:dict(prototype=e['prototype'],components={'Transform':{'parent':1}})for e in items}
        records[43650]['components']['Sprite'] = {'offset':'0,0.40625'}
        defaults = {p:dict(Sprite=dict(drawdepth='Items',noRot=True)) for p in (lower,upper)}
        library = {p:dict(parts=[dict(min=[-.2,-.2,0],max=[.2,.2,.098],label='Cloth')])for p in (lower,upper)}
        fit_piles(items,library,{},records,defaults,{lower},{lower,upper},{'CMU3DMapLinenMedicalBed'},supports_first=True)
        self.assertEqual(items[0]['renderOffset'][2],.388)
        self.assertAlmostEqual(items[1]['renderOffset'][2],.488)
