"""Blue hull light composition, orientation and unsupported overrides."""
import math
import unittest

from author_architecture_blue_tubes import ART, IDS, MODEL, OWNER
from inventory import load_yaml
from scene import resolve_direction
from sprite_states import saved_pose


class BlueHullTubeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']: m for m in load_yaml(MODEL.read_bytes())}

    def defaults(self):
        key = 'enum.PowerDeviceVisualLayers.Powered'
        rules = {v: {'visible': v} for v in (True, False)}
        return dict(Sprite=dict(sprite=ART, noRot=True,
                                layers=[dict(state='btube-empty'), dict(state='btube1', map=[key])]),
                    GenericVisualizer=dict(visuals={'enum.PowerDeviceVisuals.Powered': {key: rules}}))

    def test_cardinals(self):
        for direction, yaw in enumerate((0, math.pi, math.pi/2, -math.pi/2)):
            entry = dict(modelId=IDS[0], yaw=yaw, prototype=OWNER, matchKind='exact')
            self.assertTrue(resolve_direction(entry, self.library))
            self.assertEqual(entry['modelId'], IDS[direction])
            model = self.library[entry['modelId']]
            self.assertAlmostEqual(math.remainder(yaw + math.radians(model['yawOffset']), math.tau), 0)
            self.assertEqual(set(model['spriteStates']), {'btube-empty', 'btube1'})

    def test_power_overlay(self):
        for model in self.library.values():
            state, reason = saved_pose(model, self.defaults(), {'Transform': {}}, str)
            self.assertEqual(state, 'btube1', reason)
            for component in ('Sprite', 'Appearance', 'GenericVisualizer'):
                self.assertIsNone(saved_pose(model, self.defaults(), {component: {}}, str)[0])
            for layer in range(2):
                default = self.defaults()
                default['Sprite']['layers'][layer]['visible'] = False
                self.assertIsNone(saved_pose(model, default, {}, str)[0])
            default = self.defaults()
            default['GenericVisualizer']['visuals'].clear()
            self.assertIsNone(saved_pose(model, default, {}, str)[0])

    def test_housing_reaches_the_wall(self):
        for d, mid in enumerate(IDS):
            model = self.library[mid]
            axis = 1 if d < 2 else 0
            bound = 'min' if d in (0, 3) else 'max'
            edge = -.5 if bound == 'min' else .5
            for state in model['spriteStates'].values():
                parts = state['frames'][0]['parts']
                self.assertTrue(any(float(p[bound].split(',')[axis]) == edge for p in parts))
                for part in parts:
                    self.assertGreater(float(part['min'].split(',')[2]), 2.3)
                    self.assertLess(float(part['max'].split(',')[2]), 2.76)
