import math
import unittest

from layout import back_wall_mount_offset
from station_sign_mounts import frame_offset, open_face


class StationSignMountTests(unittest.TestCase):
    def test_recessed_panel_and_blocked_face(self):
        plate = [dict(min=[-.2,-.516,1.4],max=[.2,-.501,1.9])]
        wall = [dict(min=[-.5,-.47,0],max=[.5,.47,2.8]),
                dict(min=[-.5,-.478,.5],max=[.5,-.47,2.3],surface='panel')]
        offset = back_wall_mount_offset(plate,0,wall,0,(0,0),flush_sign=True)
        self.assertAlmostEqual(plate[0]['max'][1]+offset[1],-.478)
        yaw=open_face(math.pi,0,lambda dx,dy: (dx,dy) in {(0,1),(-1,0)})
        self.assertAlmostEqual(math.remainder(yaw,math.tau),0)

    def test_contact_uses_material_directly_behind_the_plate(self):
        plate = {'parts':[dict(min=[-.2,-.517,.6],max=[.2,-.501,.95])]}
        brace = dict(min=[-.05,-.02,.65],max=[.05,.02,.9])
        post = dict(min=[.4,-.08,0],max=[.5,.08,1.1])
        cap = dict(min=[-.5,-.09,1],max=[.5,.09,1.1])
        self.assertIsNone(frame_offset(plate,0,[post,cap],0))
        self.assertIsNone(frame_offset(plate,0,[brace],math.pi/2))
        for yaw in (0,math.pi/2):
            offset = frame_offset(plate,yaw,[post,cap,brace],yaw)
            self.assertAlmostEqual(offset[0],-.481*math.sin(yaw))
            self.assertAlmostEqual(offset[1],.481*math.cos(yaw))
