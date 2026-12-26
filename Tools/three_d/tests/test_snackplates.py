# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_snackplates import CLOTHING, MODEL, Sources
from inventory import load_yaml
from placement import vector


class SnackPlatesTest(unittest.TestCase):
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
                self.assertTrue(np.all(top[span]==z),m['id'])
                self.assertGreaterEqual(z,0)
                self.assertGreater(w,z)
                top[span]=w
                actual[span]=list(bytes.fromhex(part['color'][1:].ljust(8,'F')))
            np.testing.assert_array_equal(image,actual)



            self.assertEqual(m['sourcePrototypes'],[m['referencePrototype']])
            self.assertTrue(m['useEntityRotation'])
            self.assertFalse(any('surface' in p for p in m['parts']))


    def test_fort_mcneil_cooked_sausage_rests_on_logs_in_every_pose(self):
        from build_models import WORLD_SOURCE
        from headwear_placement import apply
        camp = next(m for m in load_yaml((WORLD_SOURCE/'cmu_map_campfires.yml').read_bytes())
                    if m['id'] == 'CMU3DMapBurningCampfire')
        food = next(m for m in self.entries if m['referencePrototype'] == 'FoodMeatSausageCooked')
        models = {m['id']:m for m in (camp, food)}
        frames = [f for state in camp['spriteStates'].values() for f in state['frames']]
        self.assertEqual(len(frames), 6)
        for pose in frames:
            # Scene boxes retain their extent after the label is stripped.
            self.assertEqual(min(vector(p['min'])[2] for p in pose['parts']), 0)
            for part in pose['parts']:
                self.assertEqual(vector(part['max'])[2] > .23201, part['label']=='Flame')
            actors = [dict(id=uid, prototype=m['referencePrototype'], modelId=m['id'],
                           matchKind='exact', position=pos, yaw=0, geometryKey=uid)
                      for uid,m,pos in ((7209,camp,[46.5,42.5,0]), (7232,food,[46.58658,42.50152,0]))]
            records = {v['id']:dict(prototype=v['prototype'],components={'Transform':{'parent':1}})
                       for v in actors}
            apply(actors, models, {7209:pose['parts']}, records,
                  {'FoodMeatSausageCooked':{'Sprite':{'drawdepth':'Items'}}})
            self.assertEqual(actors[1]['renderOffset'], [-1/32,-1/32,.234])
