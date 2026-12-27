import math
import unittest

import build_models as bm
from cryo_window_placement import WINDOW, apply
from inventory import load_yaml
from placement import vector


class CryoWindowPlacementTest(unittest.TestCase):
    def test_hybrisa_jambs_keep_exterior_faces_and_clear_full_size_tanks(self):
        model = next(m for m in load_yaml((bm.WORLD_SOURCE / 'garrison_environment.yml').read_bytes())
                     if m['id'] == WINDOW)
        tank = dict(id=50077, modelId='CMU3DMapRMCAlienTank', yaw=0, matchKind='exact', position=[.5, .5, 0])
        for degrees in (-90, 90, 180):
            window = dict(id=11336, modelId=WINDOW, yaw=math.radians(degrees),
                          matchKind='exact', position=tank['position'])
            variants = {}
            records = {uid: {'components': {'Transform': {'parent': 2}}} for uid in (50077, 11336)}
            records[50077]['components']['Transform']['parent'] = 3
            apply([tank, window], {WINDOW: model}, records, variants)
            self.assertNotIn('geometryKey', window)
            records[50077]['components']['Transform']['parent'] = 2
            apply([tank, window], {WINDOW: model}, records, variants)
            if degrees == 180:
                self.assertNotIn('geometryKey', window)
                continue
            limit = -(14 if degrees == 90 else 13) / 32 - .002
            for original, fitted in zip(model['parts'], variants[window['geometryKey']], strict=True):
                self.assertEqual(original['min'], fitted['min'])
                self.assertEqual(original['color'], fitted['color'])
                self.assertEqual(original['label'], fitted['label'])
                x, y, z = vector(original['max'])
                self.assertEqual(fitted['max'], [x, min(y, limit), z])
                self.assertLess(vector(original['min'])[1], fitted['max'][1])
