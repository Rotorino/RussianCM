"""Stock chute artwork, clear opening and unsupported-state fallback."""
import unittest
from itertools import combinations

import numpy as np

from author_map_scrapchutes import ART, MODEL, OWNER, STATE
from inventory import load_yaml
from layout import vector
from scene import normalize_tint
from sprite_states import saved_pose


class ScrapChuteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model,=load_yaml(MODEL.read_bytes())

    def test_source(self):
        self.assertEqual(self.model['sourcePrototypes'],[OWNER])
        default=dict(Sprite=dict(type='Sprite',sprite=ART,state=STATE))
        for saved,expected in [({},STATE),({'Sprite':{'state':'other'}},None),
                               ({'Sprite':{'offset':'0,1'}},None),({'Sprite':{'noRot':True}},None)]:
            state,reason=saved_pose(self.model,default,saved,normalize_tint)
            self.assertEqual(state,expected,reason)

    def test_recess(self):
        boxes=[(vector(p['min']),vector(p['max']))for p in self.model['parts']]
        self.assertAlmostEqual(min(a[2]for a,b in boxes),-.01)
        self.assertEqual(max(b[2]for a,b in boxes),.75)
        for (a,b),(c,d) in combinations(boxes,2):
            self.assertFalse((np.minimum(b,d)-np.maximum(a,c)>1e-6).all())
        for x in range(-5,6):
            for y in range(-7,-2):
                top=max(b[2]for a,b in boxes if a[0]<(x+.5)/32<b[0] and a[1]<(y+.5)/32<b[1])
                self.assertAlmostEqual(top,7/16)
