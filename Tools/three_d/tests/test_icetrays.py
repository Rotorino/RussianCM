import math
import unittest

from ice_tray_placement import align_tray
from scene import WorldTransforms


class IceTraysTest(unittest.TestCase):
    def place(self, x, local=0, grid=0):
        records = {
            1: dict(prototype='', components=dict(MapGrid={}, Transform=dict(rot=f'{grid} rad'))),
            2: dict(prototype='RMCIceSlabTray1', components=dict(
                Transform=dict(parent=1, pos=f'{x},47.74812', rot=f'{local} rad'))),
        }
        transforms = WorldTransforms(records)
        entity = dict(id=2, yaw=transforms.resolve(2)[2])
        align_tray(entity, transforms)
        self.assertEqual(records[2]['components']['Transform']['pos'], f'{x},47.74812')
        return entity.get('materialOffset')

    def test_shiva_second_row(self):
        self.assertAlmostEqual(self.place(213.46663)[0], .03337)
        self.assertAlmostEqual(self.place(209.48053, grid=math.pi/2)[1], .01947)

    def test_preserve_rotated_or_free_placement(self):
        self.assertIsNone(self.place(209.48053, local=math.pi/2))
        self.assertIsNone(self.place(209.125))
        self.assertIsNone(self.place(209.5))
