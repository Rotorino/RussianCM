"""Wall paper keeps the visible print on an open face of the supporting tile."""
import math
import unittest

from author_map_station_posters import MODEL, RSI
from inventory import load_yaml
from station_sign_mounts import open_face, wall_sign
from wall_paper import validate


class StationPrintTest(unittest.TestCase):
    def test_print_contract(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertTrue(models)
        for model in models:
            self.assertTrue(wall_sign(validate(model)))
            self.assertEqual(model['referenceRsi'], RSI)
            self.assertEqual(model['sourcePrototypes'], [model['referencePrototype']])
            self.assertTrue(model['useEntityRotation'])
            self.assertFalse(wall_sign({**model, 'referenceRsi':'other.rsi'}))
            self.assertFalse(wall_sign({**model, 'id':'CMU3DOtherPoster'}))

    def test_lv624_corner(self):
        # UID 26183 has walls north and west. Its saved north-facing normal
        # should point toward the table to the south, including on a rotated grid.
        for grid in (0, math.pi/2, .37):
            yaw = open_face(math.pi + grid, grid, lambda x,y: (x,y) in {(0,1),(-1,0)})
            self.assertAlmostEqual(math.remainder(yaw-grid,math.tau), 0)
    def test_torn_sheet_and_shadow(self):
        models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        parts = models['PosterBroken']['parts']
        scraps = [p for p in parts if 'surface' in p]
        self.assertEqual(len(parts),12)
        self.assertEqual(len(scraps), 6)
        self.assertEqual(len({p['surface'] for p in scraps}), 6)
        paper, center, *shadow = models['PosterContrabandAtmosiaDeclarationIndependence']['parts']
        self.assertNotIn('surface', paper)
        self.assertNotIn('singleSided',center)
        self.assertEqual(len(shadow),4)
        self.assertTrue(all(p['singleSided'] for p in shadow))

    def test_squad_car_glass_return(self):
        models = load_yaml(MODEL.read_bytes())
        print_model, = (m for m in models if m['referencePrototype'] == 'PosterLegitSpaceCops')
        # UID 49 sits on wall 33 with window 11 immediately west of it.
        for grid in (0, math.pi / 2, .37):
            saved = grid - math.pi / 2
            facing = saved + math.radians(print_model.get('yawOffset', 0))
            yaw = open_face(facing, grid, lambda x, y: (x, y) == (0, 1))
            self.assertAlmostEqual(math.remainder(yaw - grid, math.tau), 0)
