# CMU14 - saved fixture artwork and contact validation.
"""Check stock artwork and same-parent support for the dropped duck."""
import unittest

import numpy as np

from author_map_lifebelts import ART, ID, MODEL, OWNER, Sources
from build_models import part_bounds
from inventory import load_yaml
from sheet_pile_placement import fit_inflatables


class InflatableDuckTest(unittest.TestCase):
    def setUp(self):
        self.duck, = load_yaml(MODEL.read_bytes())

    def test_dropped_art(self):
        self.assertEqual(self.duck['sourcePrototypes'],[OWNER])
        self.assertEqual(set(self.duck['spriteStates']),{'icon'})
        self.assertLessEqual(len(self.duck['parts']),128)
        expected = np.asarray(Sources().frame(ART,'icon'))
        actual = np.zeros_like(expected)
        for p in sorted(self.duck['parts'],key=lambda p:part_bounds(p)[1][2]):
            a,b = part_bounds(p)
            x,y = round(16+a[0]*32),round(16-b[1]*32)
            r,t = round(16+b[0]*32),round(16-a[1]*32)
            actual[y:t,x:r]=list(bytes.fromhex(p['color'][1:]))+[255]
        np.testing.assert_array_equal(actual,expected)

    def test_parent_and_yaw(self):
        water = 'CMU3DRMCEntityDesertWaterDeep'
        library = {ID:self.duck,water:dict(parts=[dict(min='-.5,-.5,.008',max='.5,.5,.012')])}
        item = dict(id=1,position=[0,0,0],matchKind='exact',modelId=ID,yaw=0)
        floor = dict(item,id=2,modelId=water)
        records = {i:dict(components=dict(Transform=dict(parent=i))) for i in (1,2)}
        fit_inflatables([item,floor],library,{},records)
        self.assertNotIn('renderOffset',item)
        records[2]=records[1]
        item['yaw']=1
        fit_inflatables([item,floor],library,{},records)
        self.assertNotIn('renderOffset',item)
        item['yaw']=0
        fit_inflatables([item,floor],library,{},records)
        self.assertEqual(item['renderOffset'],[0,0,.012])
