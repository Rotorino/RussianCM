"""Hunter ship lower deck elbows meet the tee and the west straight."""
import unittest

import numpy as np

import build_models as bm
from author_map_hunterpipes import MODEL
from inventory import load_yaml


class HunterPipeTest(unittest.TestCase):
    def test_castings(self):
        views = {}
        for model in load_yaml(MODEL.read_bytes()):
            reference, _ = bm.reference_frame(model, {})
            texels = np.array(reference)
            texels[texels[:, :, 3] == 0] = 0
            self.assertFalse(model['useEntityRotation'])
            self.assertLessEqual(len(model['parts']), 128)
            xx, yy = np.meshgrid((np.arange(32)-15.5)/32, (15.5-np.arange(32))/32)
            plan = np.zeros_like(texels)
            heights = np.zeros((32, 32))
            for panel in model['parts']:
                low, high = bm.part_bounds(panel)
                self.assertEqual(low[2], 0)
                mask = (low[0] < xx) & (xx < high[0]) & (low[1] < yy) & (yy < high[1])
                self.assertFalse(heights[mask].any())
                heights[mask] = high[2]
                plan[mask] = list(bytes.fromhex(panel['color'][1:])) + [255]
            np.testing.assert_array_equal(plan, texels)
            views[model['referenceDirection']] = heights
        self.assertEqual(set(views), {2, 3, 4, 6})
        for left, right in [(views[4][:, -1], views[2][:, 0]),
                            (views[6][:, -1], views[3][:, 0]),
                            (views[2][-1], views[6][0])]:
            self.assertEqual(np.count_nonzero(left), 5)
            np.testing.assert_array_equal(left > 0, right > 0)
