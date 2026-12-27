import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from elevation import Field


class SourceStairTests(unittest.TestCase):
    def test_rotated_taper_uses_mesh_footprint_across_cell_boundary(self):
        ramp = dict(tile='0,0', direction='1,1', bottom=0, top=.52,
                    sourcePrototype='RMCHybrisaStairsPerspective', treadYaw=315,
                    treads=[dict(bounds='-.5,.25,.5,.5', height=.52)])
        field = Field({'ramps': [ramp]})
        self.assertEqual(field.height(.5, 1.1), .52)
        self.assertEqual(field.height(.5, .4), 0)
        with self.assertRaises(ValueError):
            Field({'ramps': [{**ramp, 'treads': []}]})

    def test_empty_part_of_cap_remains_at_base_height(self):
        ramp = dict(tile='-2,-1', direction='0,1', bottom=-.52, top=0,
                    sourcePrototype='CMUStairsEngineerTemple',
                    treads=[dict(bounds='-.5,-.1,.25,.125', height=.52)],
                    landingStrips=['0,.625,.75,1'])
        field = Field({'regions': [dict(bounds='-2,-1,-1,0', height=-.52)], 'ramps': [ramp]})
        self.assertEqual(field.height(-1.5, -.98), -.52)
        self.assertEqual(field.height(-1.5, -.5), 0)
        self.assertEqual(field.height(-1.5, -.01), 0)
        self.assertEqual(field.height(-1.1, -.01), -.52)


if __name__ == '__main__':
    unittest.main()
