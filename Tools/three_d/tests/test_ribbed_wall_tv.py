import unittest

import build_models as bm
import inventory
from layout import ribbed_wall_tv_parts, vector


class RibbedWallTvTests(unittest.TestCase):
    def test_raised_housing_preserves_the_recessed_bracket(self):
        models = inventory.load_yaml((bm.WORLD_SOURCE / 'garrison_utilities.yml').read_bytes())
        parts = next(m['parts'] for m in models if m['id'] == 'CMU3DWallTelevision')
        fitted = ribbed_wall_tv_parts(parts)
        self.assertEqual(len(fitted), len(parts))
        bracket, = [part for part in fitted if part['label'] == 'wall support']
        housing, = [part for part in fitted if part['label'] == 'TV housing']
        self.assertEqual(bracket['max'][1], -.544)
        self.assertEqual(housing['max'][1], -.582)
        self.assertEqual(housing['min'][2], 1.53)
        for original, raised in zip(parts, fitted):
            self.assertEqual(raised['label'], original['label'])
            self.assertAlmostEqual(raised['min'][2] - vector(original['min'])[2], .35)
            self.assertAlmostEqual(raised['min'][1] - vector(original['min'])[1], -.07)
            if raised is not bracket:
                self.assertGreater(raised['min'][2], 1.52365)
