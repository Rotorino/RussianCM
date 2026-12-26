"""The original machines, separate grids and absent belts keep their offsets."""
import math
import unittest

from reclaimer_placement import seat_intake


class ReclaimerPlacementTest(unittest.TestCase):
    def test_support(self):
        for parent, yaw, visible, x, proto, side, expected in [
                (1, 90, True, 4, 'CMURecycler', 'East', .176),
                (1, -90, True, 4, 'CMURecycler', 'West', .176),
                (1, -90, True, 4, 'Recycler', 'East', 0),
                (1, 90, False, 4, 'CMURecycler', 'East', 0),
                (1, 90, True, 4, 'CMURecycler', 'North', 0),
                (1, 90, True, 5, 'CMURecycler', 'East', 0),
                (2, 90, True, 4, 'CMURecycler', 'East', 0),
                (1, 0, True, 4, 'CMURecycler', 'East', 0)]:
            machine = dict(id=1, position=[4,5,0], prototype=proto, modelId='CMU3DShipRecycler'+side, matchKind='exact')
            belt = dict(id=2, position=[x,5,0], prototype='ConveyorBelt', modelId='CMU3DConveyorBelt',
                        yaw=math.radians(yaw), matchKind='exact')
            records = {1: dict(components=dict(Transform=dict(parent=1))),
                       2: dict(components=dict(Transform=dict(parent=parent), Sprite=dict(visible=visible)))}
            seat_intake([machine,belt],records)
            self.assertEqual(machine.get('renderOffset', [0,0,0]), [0,0,expected])
            self.assertEqual(machine['position'], [4,5,0])
