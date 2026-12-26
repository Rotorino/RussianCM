# CMU14 - saved fixture artwork and contact validation.
"""Portable IV stand opaque contour and state boundary."""
import unittest
import numpy as np
from author_map_foldediv import Sources, ART, STATE, geometry
from scene import resolve_fold_pose, packed_iv_stand
from sheet_pile_placement import place_training_sets


class FoldedIVTest(unittest.TestCase):
    def test_transparent_reagent_and_open_legs(self):
        source=Sources()
        self.assertIsNone(source.frame(ART,'reagent0').getbbox())
        image=source.frame(ART,STATE)
        expected=np.array(image)
        expected[expected[:,:,3]==0]=0
        actual=np.zeros_like(expected)
        parts=list(geometry(image))
        self.assertLessEqual(len(parts),128)
        for p in parts:
            x,y,z=p['min']
            u,v,w=p['max']
            self.assertTrue(x<u and y<v and z==0 and w>0)
            actual[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]=[
                *bytes.fromhex(p['color'][1:]),255]
        np.testing.assert_array_equal(actual,expected)
        self.assertEqual(int((actual[:,:,3]>0).sum()),147)

    def test_folded_only(self):
        name='CMU3DMapFoldedIV'
        owner='AU14IVFoldableFolded'
        model=dict(id=name,folded=True,parts=list(geometry(Sources().frame(ART,STATE))))
        item=dict(prototype=owner,modelId=name,matchKind='exact',position=[.5,.5,0],yaw=0)
        self.assertTrue(resolve_fold_pose(item,{'folded':True},{name:model}))
        self.assertFalse(resolve_fold_pose(dict(item),{'folded':False},{name:model}))
        self.assertFalse(packed_iv_stand(item,{},dict(components={'IVDrip':{'fillPercentage':10}})))
        records={u:dict(prototype=owner,components={'Transform':{'parent':1}})for u in (120,121)}
        rows=[dict(item,id=u,renderOffset=[0,0,.862]) for u in reversed(records)]
        place_training_sets(rows,{name:model},{},records,name)
        self.assertEqual([e['renderOffset'][2]for e in rows],[.977,.862])
