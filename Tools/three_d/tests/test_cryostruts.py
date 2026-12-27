"""The cryogenic supply row is a pair of opposing structural supports."""
import unittest

import numpy as np

import build_models as bm
from author_map_cryostruts import MODEL
from inventory import load_yaml


class CryoStrutTest(unittest.TestCase):
    def test_plan_and_mount(self):
        views = []
        for model in load_yaml(MODEL.read_bytes()):
            reference, _ = bm.reference_frame(model, {})
            texels = np.asarray(reference).copy()
            texels[texels[:, :, 3] == 0] = 0
            self.assertEqual(model['referenceTint'], '#3D3D29FF')
            self.assertEqual(model['bakedSpriteTint'], model['referenceTint'])
            self.assertLessEqual(len(model['parts']), 128)
            xx, yy = np.meshgrid((np.arange(32)-15.5)/32, (15.5-np.arange(32))/32)
            plan = np.zeros((32, 32, 4), np.uint8)
            heights = np.zeros((32, 32))
            bounds = []
            for panel in model['parts']:
                low, high = bm.part_bounds(panel)
                bounds.append((np.array(low), np.array(high)))
                mask = ((low[0] < xx) & (xx < high[0]) & (low[1] < yy) &
                        (yy < high[1]) & (high[2] > heights))
                plan[mask] = [*bytes.fromhex(panel['color'][1:]), 255]
                heights[mask] = high[2]
            np.testing.assert_array_equal(plan, texels)
            views.append(plan)
            # Every solid must have a nonzero face path to a foot.
            feet = {i for i, (lo, _) in enumerate(bounds) if lo[2] == 0}
            self.assertEqual(len(feet), 2)
            while True:
                connected = feet.copy()
                for i, (lo, hi) in enumerate(bounds):
                    if i in feet:
                        continue
                    for j in feet:
                        l, h = bounds[j]
                        overlap = np.minimum(h, hi)-np.maximum(l, lo)
                        if min(overlap) >= -1e-6 and sum(overlap > 1e-6) >= 2:
                            connected.add(i)
                            break
                if connected == feet:
                    break
                feet = connected
            self.assertEqual(len(feet), len(bounds))
        np.testing.assert_array_equal(views[0][:, ::-1], views[1])
