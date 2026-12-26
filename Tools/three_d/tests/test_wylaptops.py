# CMU14 - map fixture review.
import unittest

import numpy as np

from author_map_wylaptops import ART, MODEL, OWNER, STATE, Sources
from inventory import load_yaml
from placement import vector


class LaptopTest(unittest.TestCase):
    def test_unfolded_panels(self):
        laptop, = load_yaml(MODEL.read_bytes())
        self.assertEqual(laptop['sourcePrototypes'], [OWNER])
        self.assertEqual(laptop['referenceState'], 'laptop_off_objective')
        expected = np.asarray(Sources().frame(ART, STATE))
        actual = np.zeros_like(expected)
        for p in laptop['parts']:
            if p['label'] == 'Rubber pad':
                continue
            x, y, z = vector(p['min'])
            a, b, c = vector(p['max'])
            if p['label'] in ('Glass', 'Lid bezel'):
                top, bottom = 14-round((c-.04)*32), 14-round((z-.04)*32)
            else:
                top, bottom = round(18.5-b*32), round(18.5-y*32)
            actual[top:bottom, 16+round(x*32):16+round(a*32)] = (*bytes.fromhex(p['color'][1:]), 255)
        np.testing.assert_array_equal(actual, expected)

    def test_pad_clearance(self):
        laptop, = load_yaml(MODEL.read_bytes())
        pads = [p for p in laptop['parts'] if vector(p['min'])[2] == 0]
        self.assertEqual(len(pads), 4)
        self.assertTrue(all(p['label'] == 'Rubber pad' for p in pads))
        self.assertEqual(min(vector(p['min'])[2] for p in laptop['parts'] if p not in pads), .006)
