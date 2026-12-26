# CMU14 - saved fixture artwork and contact validation.
"""No-smoking enamel silhouette and measured mounting depth."""
import math
import unittest

import numpy as np

from author_map_nosmoking import MODEL, OWNER, RSI, Sources, sign
from inventory import load_yaml
from layout import back_wall_mount_offset
from placement import vector
from station_sign_mounts import open_face


class NoSmokingSignTest(unittest.TestCase):
    def test_enamel_and_open_pixels(self):
        model, = load_yaml(MODEL.read_bytes())
        self.assertEqual(model['sourcePrototypes'], [OWNER])
        self.assertEqual(model['referenceRsi'], RSI)
        self.assertEqual(model['referenceState'], 'nosmoking')
        image = np.zeros((32,32,4),dtype=np.uint8)
        for p in model['parts']:
            self.assertNotIn('surface',p)
            x,y,z = vector(p['min'])
            u,v,w = vector(p['max'])
            self.assertEqual(v,-.501)
            self.assertEqual(y,-.514 if p['label'].startswith('Raised') else -.512)
            span = np.s_[round(16-(w-1.9)*32):round(16-(z-1.9)*32),round(16+x*32):round(16+u*32)]
            self.assertFalse(image[span].any())
            image[span] = list(bytes.fromhex(p['color'][1:].ljust(8,'F')))
        expected = np.array(Sources().frame(RSI,'nosmoking'))
        expected[expected[:,:,3]==0] = 0
        np.testing.assert_array_equal(image,expected)

    def test_wall_face_and_panel_ribs(self):
        yaw = open_face(0,0,lambda x,y: (x,y) in {(0,-1),(-1,0)})
        self.assertAlmostEqual(yaw,math.pi)
        parts = load_yaml(MODEL.read_bytes())[0]['parts']
        wall = [dict(min='-.5,-.5,0',max='.5,.526,2.51'),
                dict(min='-.262,.53,1.9',max='.262,.542,1.995')]
        fit = back_wall_mount_offset(parts,yaw,wall,0,[0,0],flush_sign=True)
        np.testing.assert_allclose(fit,[0,.041,0],atol=1.e-6)
        self.assertEqual(sign()['backWallMountTargets'].count('RMCWallHybrisaMedical'),1)

    # CMU14 - the doorside panels are recessed from the nominal tile face.
    def test_panel_clearance_all_directions(self):
        actual, = load_yaml(MODEL.read_bytes())
        self.assertEqual(sign()['backWallMountTargets'], actual['backWallMountTargets'])
        targets = {'CMUWallCharonsCrucible', 'RMCWallKutjevo', 'RMCWallKutjevoHull'}
        self.assertTrue(targets.issubset(actual['backWallMountTargets']))
        wall = [dict(min='-.478,-.478,.24', max='.478,.478,2.3')]
        for n in range(4):
            yaw = n*math.pi/2
            offset = back_wall_mount_offset(actual['parts'],yaw,wall,0,[0,0],flush_sign=True)
            np.testing.assert_allclose(offset,[-math.sin(yaw)*.023,math.cos(yaw)*.023,0],atol=1e-6)
