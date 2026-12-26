# CMU14 - saved fixture artwork and contact validation.
"""Directional and wall-mount contracts for the court hoop."""
import math
import unittest
from author_map_courthoops import ART, IDS, MODEL, OWNER
from inventory import load_yaml
from layout import back_wall_mount_offset
from placement import vector
from scene import normalize_tint, resolve_direction
from sprite_states import saved_pose


class CourtHoopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library={m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_source_order_and_fallback(self):
        for i,turn in enumerate([0,2,1,-1]):
            item=dict(modelId=IDS[0],yaw=turn*math.pi/2)
            self.assertTrue(resolve_direction(item,self.library))
            self.assertEqual(item['modelId'],IDS[i])
            m=self.library[item['modelId']]
            defaults=dict(Sprite=dict(sprite=ART,state='hoop'))
            self.assertEqual(saved_pose(m,defaults,{},normalize_tint),('hoop',None))
            self.assertIsNone(saved_pose(m,defaults,{'Sprite':dict(state='unknown')},normalize_tint)[0])

    def test_rear_rail(self):
        rail=[dict(min=[-.0625,-.5,0],max=[.0625,-.40625,1],surface='CMU3DWireRailSurface02')]
        for side,index in [(1,2),(-1,3)]:
            m=self.library[IDS[index]]
            self.assertEqual(m['backWallMountTargets'],['RMCBarricadeWireRail'])
            yaw=side*math.pi/2
            result=back_wall_mount_offset(m['parts'],yaw,rail,-yaw,(0,0),flush_sign=True)
            self.assertAlmostEqual(result[0],side/32)
            self.assertAlmostEqual(result[1],0)

    def test_all_parts_connected_to_static_post(self):
        for m in self.library.values():
            bounds=[(vector(p['min']),vector(p['max']))for p in m['parts']]
            connected={i for i,(lo,hi)in enumerate(bounds) if lo[2]==0}
            self.assertTrue(connected)
            while True:
                found={i for i,(a,b)in enumerate(bounds) if any(
                    all(max(a[k],bounds[j][0][k])<=min(b[k],bounds[j][1][k])for k in range(3))
                    for j in connected)}
                if found==connected:
                    break
                connected=found
            self.assertEqual(len(connected),len(bounds))
