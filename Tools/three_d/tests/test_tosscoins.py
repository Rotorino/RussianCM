# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_tosscoins import COINS, MODEL, Sources
from inventory import load_yaml
from placement import vector


class TossCoinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_both_faces(self):
        self.assertEqual(set(COINS),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),len(COINS))
        src=Sources()
        for m in self.entries:
            self.assertEqual(m['parts'], m['spriteStates'][m['referenceState']]['frames'][0]['parts'])
            for state, pose in m['spriteStates'].items():
                self.check_face(src, m, state, pose['frames'][0]['parts'])

    def check_face(self, src, m, state, parts):
        image=np.asarray(src.frame(m['referenceRsi'],state)).copy()
        image[image[:,:,3]==0]=0
        actual=np.zeros_like(image)
        top=np.zeros((32,32))
        self.assertLessEqual(len(parts),128)
        for part in parts:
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
        self.assertFalse(any('surface' in p for p in parts))

    def test_current_value_selects_coin_and_rejects_unknown_faces(self):
        from scene import normalize_tint
        from sprite_states import saved_pose
        for m in self.entries:
            base = m['referenceState']
            defaults = {'Sprite': {'sprite': m['referenceRsi'], 'state': base},
                        'Dice': {'sides': 2, 'currentValue': 1}}
            for face in (1, 2, 0, True, 3):
                pose, reason = saved_pose(m, defaults, {'Dice': {'currentValue': face}}, normalize_tint)
                if type(face) is int and face in (1, 2):
                    self.assertEqual((pose, reason), (base[:-1] + str(face), None))
                else:
                    self.assertIsNone(pose)
                    self.assertTrue(reason)
