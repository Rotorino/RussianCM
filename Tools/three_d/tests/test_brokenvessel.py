# CMU14 - saved fixture artwork and contact validation.
"""A fallen shell keeps the three antialiased fracture pixels."""
import unittest

import numpy as np

from author_map_brokenvessel import ART, MODEL, OWNER, STATE, Sources
from build_models import part_bounds
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class BrokenVesselTest(unittest.TestCase):
    def setUp(self):
        self.model, = load_yaml(MODEL.read_bytes())

    def test_translucent_edge_has_no_opaque_backing(self):
        parts = self.model['parts']
        self.assertLessEqual(len(parts),128)
        actual = np.zeros((32,32,4),dtype=np.uint8)
        for p in sorted(parts,key=lambda p:part_bounds(p)[1][2]):
            a,b = part_bounds(p)
            x,y = round(16+a[0]*32),round(16-b[1]*32)
            r,t = round(16+b[0]*32),round(16-a[1]*32)
            color = list(bytes.fromhex(p['color'][1:]))
            if len(color)==4:
                self.assertTrue(p['singleSided'])
                self.assertFalse(actual[y:t,x:r,3].any())
            else:
                color.append(255)
            actual[y:t,x:r]=color
        np.testing.assert_array_equal(actual,np.asarray(Sources().frame(ART,STATE)))

    def test_broken_owner(self):
        self.assertEqual(self.model['sourcePrototypes'],[OWNER])
        item=dict(prototype=OWNER,modelId=self.model['id'],matchKind='exact',yaw=0)
        defaults=dict(Sprite=dict(sprite=ART,state=STATE))
        self.assertTrue(resolve_scene_pose(item,self.model,defaults,{'Transform':{}},normalize_tint))
        self.assertEqual(item['spriteState'],STATE)
