# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_paperbits import CLOTHING, MODEL, Sources
from inventory import load_yaml
from placement import vector


class PaperBitsTest(unittest.TestCase):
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

    def test_scrap_on_cabinet_with_vase(self):
        from build_models import WORLD_SOURCE
        from headwear_placement import apply
        paper = next(m for m in self.entries if m['referencePrototype'] == 'PaperScrap')
        models = {paper['id']: paper}
        for file in ('cmu_map_filing_cabinets.yml', 'planet_vases.yml'):
            models.update({m['id']: m for m in load_yaml((WORLD_SOURCE/file).read_bytes())})
        vase = 'CMU3DPlanetRMCFlowerVase'
        for has_vase in (False, True):
            keys = [paper['id'], 'CMU3DFilingCabinet'] + ([vase] if has_vase else [])
            actors = [dict(id=i, prototype=k, modelId=k, matchKind='exact', position=[0,0,0], yaw=0)
                      for i,k in enumerate(keys, 2)]
            records = {v['id']:dict(prototype=v['prototype'],components={'Transform':{'parent':1}})
                       for v in actors}
            if has_vase:
                actors[-1]['renderOffset'] = [-.3125, .9375, 0]
            apply(actors, models, {}, records, {paper['id']:{'Sprite':{'drawdepth':'Items'}}})
            self.assertEqual(actors[0]['renderOffset'], [0, -.03125 if has_vase else 0, 1.467])
            if has_vase:
                self.assertEqual(actors[-1]['renderOffset'], [-.3125, .9375, 0])
